from flask import Blueprint, request, jsonify, session
from database import get_db_connection
from services.ai_matching import evaluate_and_split_donation

ngo_bp = Blueprint("ngo", __name__, url_prefix="/api/ngo")


def _require_ngo(conn):
    uid = session.get("user_id")
    if not uid or session.get("role") != "ngo":
        return None, None
    user = conn.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (uid,)).fetchone()
    if not user:
        return None, None
    ngo = conn.execute("SELECT * FROM ngos WHERE user_id = ?", (uid,)).fetchone()
    return user, ngo


def _recalculate_donation_status(conn, donation_id, updated_by, note=None):
    matches = conn.execute('''
        SELECT * FROM matching_results WHERE donation_id = ? AND decision_status != 'Rejected'
    ''', (donation_id,)).fetchall()

    donation = conn.execute("SELECT * FROM donations WHERE id = ?", (donation_id,)).fetchone()
    if not donation:
        return

    if not matches:
        new_status = "Pending"
        alloc_sum = 0
    else:
        alloc_sum = sum(m["allocated_meals"] for m in matches)
        statuses = {m["decision_status"] for m in matches}
        if statuses == {"Delivered"}:
            new_status = "Delivered"
        elif "Collected" in statuses or "Delivered" in statuses:
            new_status = "Collected"
        elif "Accepted" in statuses:
            new_status = "Accepted"
        else:
            new_status = "Matched"

    conn.execute("UPDATE donations SET status = ?, allocated_meals = ? WHERE id = ?", (new_status, alloc_sum, donation_id))
    if note:
        conn.execute('''
            INSERT INTO donation_tracking_history (donation_id, status, notes, updated_by)
            VALUES (?, ?, ?, ?)
        ''', (donation_id, new_status, note, updated_by))


@ngo_bp.route("/profile", methods=["GET"])
def get_ngo_profile():
    conn = get_db_connection()
    try:
        user, ngo = _require_ngo(conn)
        if not ngo:
            return jsonify({"error": "Unauthorized. Please log in as an NGO."}), 401
        return jsonify({"ngo": dict(ngo), "user": dict(user)}), 200
    finally:
        conn.close()


@ngo_bp.route("/profile", methods=["PUT"])
def update_ngo_profile():
    conn = get_db_connection()
    try:
        user, ngo = _require_ngo(conn)
        if not ngo:
            return jsonify({"error": "Unauthorized. Please log in as an NGO."}), 401

        data = request.get_json(silent=True) or {}
        try:
            service_area = float(data.get("service_area_km", ngo["service_area_km"]))
            max_cap = int(data.get("max_capacity", ngo["max_capacity"]))
            volunteers = int(data.get("available_volunteers", ngo["available_volunteers"]))
            if service_area <= 0 or max_cap < ngo["current_load"] or volunteers < 0:
                return jsonify({"error": "Invalid capacity/service area values."}), 400
        except ValueError:
            return jsonify({"error": "Numeric fields must be valid numbers."}), 400

        pref = str(data.get("food_preference", ngo["food_preference"])).strip()
        if pref not in ("Vegetarian", "Non-Vegetarian", "Both"):
            return jsonify({"error": "Invalid food preference."}), 400

        conn.execute('''
            UPDATE ngos SET address = ?, city = ?, service_area_km = ?, food_preference = ?,
                max_capacity = ?, available_volunteers = ? WHERE id = ?
        ''', (str(data.get("address", ngo["address"])).strip(), str(data.get("city", ngo["city"])).strip(),
              service_area, pref, max_cap, volunteers, ngo["id"]))
        conn.commit()
        return jsonify({"message": "NGO profile updated.", "ngo": dict(conn.execute("SELECT * FROM ngos WHERE id = ?", (ngo["id"],)).fetchone())}), 200
    finally:
        conn.close()


@ngo_bp.route("/requests", methods=["GET"])
def get_ngo_requests():
    conn = get_db_connection()
    try:
        user, ngo = _require_ngo(conn)
        if not ngo:
            return jsonify({"error": "Unauthorized. Please log in as an NGO."}), 401

        rows = conn.execute('''
            SELECT mr.*, d.food_name, d.description, d.quantity_meals as total_donation_meals,
                   d.food_category, d.preparation_time, d.expiry_time, d.pickup_address,
                   d.status as donation_status, dn.organization_name as donor_org, u.phone as donor_phone
            FROM matching_results mr
            JOIN donations d ON mr.donation_id = d.id
            JOIN donors dn ON d.donor_id = dn.id
            JOIN users u ON dn.user_id = u.id
            WHERE mr.ngo_id = ?
            ORDER BY mr.id DESC
        ''', (ngo["id"],)).fetchall()

        results = []
        for r in rows:
            item = dict(r)
            item["tracking_history"] = [dict(h) for h in conn.execute(
                "SELECT * FROM donation_tracking_history WHERE donation_id = ? ORDER BY id ASC", (item["donation_id"],)
            ).fetchall()]
            results.append(item)

        return jsonify({"ngo": dict(ngo), "requests": results}), 200
    finally:
        conn.close()


@ngo_bp.route("/requests/<int:match_id>/respond", methods=["POST"])
def respond_to_match(match_id):
    conn = get_db_connection()
    try:
        user, ngo = _require_ngo(conn)
        if not ngo:
            return jsonify({"error": "Unauthorized. Please log in as an NGO."}), 401

        data = request.get_json(silent=True) or {}
        action = str(data.get("action", "")).strip().lower()
        if action not in ("accept", "reject"):
            return jsonify({"error": "Action must be 'accept' or 'reject'."}), 400

        match_row = conn.execute("SELECT * FROM matching_results WHERE id = ? AND ngo_id = ?", (match_id, ngo["id"])).fetchone()
        if not match_row:
            return jsonify({"error": "Matching request not found."}), 404
        if match_row["decision_status"] != "Proposed":
            return jsonify({"error": f"Request is already '{match_row['decision_status']}'."}), 400

        cur = conn.cursor()
        donation_id = match_row["donation_id"]
        alloc_meals = match_row["allocated_meals"]

        if action == "accept":
            avail = ngo["max_capacity"] - ngo["current_load"]
            if alloc_meals > avail:
                return jsonify({"error": f"Insufficient storage capacity ({avail} meals available)."}), 400

            cur.execute("UPDATE matching_results SET decision_status = 'Accepted', updated_at = datetime('now') WHERE id = ?", (match_id,))
            cur.execute("UPDATE ngos SET current_load = current_load + ? WHERE id = ?", (alloc_meals, ngo["id"]))
            _recalculate_donation_status(conn, donation_id, user["id"], f"Accepted by {ngo['ngo_name']} ({alloc_meals} meals).")
            conn.commit()
            return jsonify({"message": f"Accepted {alloc_meals} meals successfully."}), 200
        else:
            cur.execute("UPDATE matching_results SET decision_status = 'Rejected', updated_at = datetime('now') WHERE id = ?", (match_id,))
            existing_ngos = {r["ngo_id"] for r in cur.execute("SELECT ngo_id FROM matching_results WHERE donation_id = ?", (donation_id,)).fetchall()}
            donation_row = dict(cur.execute("SELECT * FROM donations WHERE id = ?", (donation_id,)).fetchone())
            rem_donation = dict(donation_row)
            rem_donation["quantity_meals"] = alloc_meals

            candidate_ngos = [
                dict(n) for n in cur.execute('''
                    SELECT n.*, u.is_active FROM ngos n JOIN users u ON n.user_id = u.id
                    WHERE n.verified = 1 AND u.is_active = 1
                ''').fetchall() if n["id"] not in existing_ngos
            ]
            re_match = evaluate_and_split_donation(rem_donation, candidate_ngos)
            for alloc in re_match["allocations"]:
                cur.execute('''
                    INSERT INTO matching_results (
                        donation_id, ngo_id, allocated_meals, distance_km,
                        match_score, score_breakdown, decision_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'Proposed')
                ''', (donation_id, alloc["ngo_id"], alloc["allocated_meals"], alloc["distance_km"],
                      alloc["match_score"], alloc["score_breakdown"]))

            re_note = (
                f"Rejected by {ngo['ngo_name']} ({alloc_meals} meals); reallocated {re_match['allocated_meals']} meals to backup NGO(s)."
                if re_match["allocations"]
                else f"Rejected by {ngo['ngo_name']} ({alloc_meals} meals); awaiting other eligible NGOs."
            )
            _recalculate_donation_status(conn, donation_id, user["id"], re_note)
            conn.commit()
            return jsonify({"message": "Donation request rejected.", "reallocation": re_match}), 200
    finally:
        conn.close()


@ngo_bp.route("/requests/<int:match_id>/status", methods=["POST"])
def update_delivery_status(match_id):
    conn = get_db_connection()
    try:
        user, ngo = _require_ngo(conn)
        if not ngo:
            return jsonify({"error": "Unauthorized. Please log in as an NGO."}), 401

        data = request.get_json(silent=True) or {}
        next_status = str(data.get("status", "")).strip()
        if next_status not in ("Collected", "Delivered"):
            return jsonify({"error": "Status must be 'Collected' or 'Delivered'."}), 400

        match_row = conn.execute("SELECT * FROM matching_results WHERE id = ? AND ngo_id = ?", (match_id, ngo["id"])).fetchone()
        if not match_row:
            return jsonify({"error": "Allocation record not found."}), 404

        cur_status = match_row["decision_status"]
        if next_status == "Collected" and cur_status != "Accepted":
            return jsonify({"error": "Only Accepted allocations can be marked as Collected."}), 400
        if next_status == "Delivered" and cur_status != "Collected":
            return jsonify({"error": "Only Collected allocations can be marked as Delivered."}), 400

        cur = conn.cursor()
        cur.execute("UPDATE matching_results SET decision_status = ?, updated_at = datetime('now') WHERE id = ?", (next_status, match_id))
        if next_status == "Delivered":
            cur.execute("UPDATE ngos SET current_load = MAX(0, current_load - ?) WHERE id = ?", (match_row["allocated_meals"], ngo["id"]))

        _recalculate_donation_status(conn, match_row["donation_id"], user["id"],
                                     f"Marked '{next_status}' by {ngo['ngo_name']} ({match_row['allocated_meals']} meals).")
        conn.commit()
        return jsonify({"message": f"Allocation updated to {next_status}."}), 200
    finally:
        conn.close()
