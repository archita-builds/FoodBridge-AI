from flask import Blueprint, request, jsonify, session
from database import get_db_connection
from services.ai_matching import evaluate_and_split_donation

donor_bp = Blueprint("donor", __name__, url_prefix="/api/donor")


def _require_donor(conn):
    uid = session.get("user_id")
    if not uid or session.get("role") != "donor":
        return None, None
    user = conn.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (uid,)).fetchone()
    if not user:
        return None, None
    donor = conn.execute("SELECT * FROM donors WHERE user_id = ?", (uid,)).fetchone()
    return user, donor


@donor_bp.route("/donations", methods=["GET"])
def get_donor_donations():
    conn = get_db_connection()
    try:
        user, donor = _require_donor(conn)
        if not donor:
            return jsonify({"error": "Unauthorized. Please log in as a donor."}), 401

        rows = conn.execute("SELECT * FROM donations WHERE donor_id = ? ORDER BY id DESC", (donor["id"],)).fetchall()
        donations = []
        for r in rows:
            d = dict(r)
            matches = conn.execute('''
                SELECT mr.*, n.ngo_name, n.address as ngo_address, n.city as ngo_city
                FROM matching_results mr
                JOIN ngos n ON mr.ngo_id = n.id
                WHERE mr.donation_id = ?
                ORDER BY mr.match_score DESC
            ''', (d["id"],)).fetchall()
            d["matches"] = [dict(m) for m in matches]

            history = conn.execute("SELECT * FROM donation_tracking_history WHERE donation_id = ? ORDER BY id ASC", (d["id"],)).fetchall()
            d["tracking_history"] = [dict(h) for h in history]
            donations.append(d)

        return jsonify({"donor": dict(donor), "donations": donations}), 200
    finally:
        conn.close()


@donor_bp.route("/donations", methods=["POST"])
def create_donation():
    conn = get_db_connection()
    try:
        user, donor = _require_donor(conn)
        if not donor:
            return jsonify({"error": "Unauthorized. Please log in as a donor."}), 401

        data = request.get_json(silent=True) or {}
        required = ["food_name", "quantity_meals", "food_category", "preparation_time", "expiry_time"]
        missing = [f for f in required if not str(data.get(f, "")).strip()]
        if missing:
            return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

        try:
            qty = int(data["quantity_meals"])
            if qty <= 0:
                raise ValueError()
        except ValueError:
            return jsonify({"error": "Quantity of meals must be a positive integer."}), 400

        category = data["food_category"].strip()
        if category not in ("Vegetarian", "Non-Vegetarian"):
            return jsonify({"error": "Food category must be 'Vegetarian' or 'Non-Vegetarian'."}), 400

        pickup_address = str(data.get("pickup_address") or donor["address"]).strip()
        try:
            lat = float(data.get("latitude") if data.get("latitude") not in (None, "") else donor["latitude"])
            lon = float(data.get("longitude") if data.get("longitude") not in (None, "") else donor["longitude"])
        except ValueError:
            return jsonify({"error": "Invalid pickup coordinates."}), 400

        cur = conn.cursor()
        cur.execute('''
            INSERT INTO donations (
                donor_id, food_name, description, quantity_meals, allocated_meals,
                food_category, preparation_time, expiry_time, pickup_address,
                latitude, longitude, status
            )
            VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, 'Pending')
        ''', (donor["id"], data["food_name"].strip(), str(data.get("description", "")).strip(),
              qty, category, data["preparation_time"].strip(), data["expiry_time"].strip(), pickup_address, lat, lon))
        donation_id = cur.lastrowid

        cur.execute('''
            INSERT INTO donation_tracking_history (donation_id, status, notes, updated_by)
            VALUES (?, 'Pending', ?, ?)
        ''', (donation_id, f"Donation posted by {donor['organization_name']} ({qty} meals).", user["id"]))

        donation_row = dict(cur.execute("SELECT * FROM donations WHERE id = ?", (donation_id,)).fetchone())
        ngo_rows = conn.execute('''
            SELECT n.*, u.is_active FROM ngos n JOIN users u ON n.user_id = u.id
            WHERE n.verified = 1 AND u.is_active = 1
        ''').fetchall()

        ai_result = evaluate_and_split_donation(donation_row, [dict(n) for n in ngo_rows])

        if ai_result["allocations"]:
            for alloc in ai_result["allocations"]:
                cur.execute('''
                    INSERT INTO matching_results (
                        donation_id, ngo_id, allocated_meals, distance_km,
                        match_score, score_breakdown, decision_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'Proposed')
                ''', (donation_id, alloc["ngo_id"], alloc["allocated_meals"], alloc["distance_km"],
                      alloc["match_score"], alloc["score_breakdown"]))

            cur.execute("UPDATE donations SET status = 'Matched', allocated_meals = ? WHERE id = ?",
                        (ai_result["allocated_meals"], donation_id))

            split_note = (
                f"Smart Food Splitting applied across {len(ai_result['allocations'])} NGOs "
                f"({ai_result['allocated_meals']}/{qty} meals matched)."
                if ai_result["is_split"]
                else f"Matched to {ai_result['allocations'][0]['ngo_name']} ({ai_result['allocated_meals']}/{qty} meals)."
            )
            cur.execute('''
                INSERT INTO donation_tracking_history (donation_id, status, notes, updated_by)
                VALUES (?, 'Matched', ?, ?)
            ''', (donation_id, split_note, user["id"]))
        else:
            cur.execute('''
                INSERT INTO donation_tracking_history (donation_id, status, notes, updated_by)
                VALUES (?, 'Pending', 'No eligible NGO with available capacity found yet; remains Pending.', ?)
            ''', (donation_id, user["id"]))

        conn.commit()
        updated_donation = dict(conn.execute("SELECT * FROM donations WHERE id = ?", (donation_id,)).fetchone())

        return jsonify({
            "message": "Food donation submitted and processed by AI matching engine.",
            "donation": updated_donation,
            "ai_matching": ai_result
        }), 201
    finally:
        conn.close()
