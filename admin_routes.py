from flask import Blueprint, jsonify, session
from database import get_db_connection

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _require_admin(conn):
    uid = session.get("user_id")
    if not uid or session.get("role") != "admin":
        return None
    return conn.execute("SELECT * FROM users WHERE id = ? AND role = 'admin' AND is_active = 1", (uid,)).fetchone()


@admin_bp.route("/overview", methods=["GET"])
def admin_overview():
    conn = get_db_connection()
    try:
        if not _require_admin(conn):
            return jsonify({"error": "Unauthorized. Admin access required."}), 401

        stats = {
            "total_donors": conn.execute("SELECT COUNT(*) as c FROM donors").fetchone()["c"],
            "total_ngos": conn.execute("SELECT COUNT(*) as c FROM ngos").fetchone()["c"],
            "total_donations": conn.execute("SELECT COUNT(*) as c FROM donations").fetchone()["c"],
            "total_meals_donated": conn.execute("SELECT COALESCE(SUM(quantity_meals), 0) as s FROM donations").fetchone()["s"],
            "total_meals_matched": conn.execute("SELECT COALESCE(SUM(allocated_meals), 0) as s FROM donations").fetchone()["s"],
            "total_meals_delivered": conn.execute("SELECT COALESCE(SUM(allocated_meals), 0) as s FROM matching_results WHERE decision_status = 'Delivered'").fetchone()["s"],
            "split_donations_count": conn.execute('''
                SELECT COUNT(*) as c FROM (
                    SELECT donation_id FROM matching_results WHERE decision_status != 'Rejected'
                    GROUP BY donation_id HAVING COUNT(*) > 1
                )
            ''').fetchone()["c"],
        }

        status_counts = {r["status"]: r["cnt"] for r in conn.execute("SELECT status, COUNT(*) as cnt FROM donations GROUP BY status").fetchall()}
        category_counts = {r["food_category"]: r["meals"] for r in conn.execute("SELECT food_category, COALESCE(SUM(quantity_meals),0) as meals FROM donations GROUP BY food_category").fetchall()}
        users = [dict(u) for u in conn.execute("SELECT id, full_name, email, role, phone, is_active, created_at FROM users ORDER BY id DESC").fetchall()]
        donors = [dict(d) for d in conn.execute("SELECT d.*, u.full_name, u.email, u.phone, u.is_active FROM donors d JOIN users u ON d.user_id = u.id ORDER BY d.id DESC").fetchall()]
        ngos = [dict(n) for n in conn.execute("SELECT n.*, u.full_name, u.email, u.phone, u.is_active FROM ngos n JOIN users u ON n.user_id = u.id ORDER BY n.id DESC").fetchall()]
        donations = [dict(dn) for dn in conn.execute("SELECT dn.*, dr.organization_name as donor_org, dr.city as donor_city FROM donations dn JOIN donors dr ON dn.donor_id = dr.id ORDER BY dn.id DESC").fetchall()]
        matches = [dict(m) for m in conn.execute('''
            SELECT mr.*, d.food_name, d.quantity_meals as total_meals, d.food_category, dr.organization_name as donor_org, n.ngo_name
            FROM matching_results mr JOIN donations d ON mr.donation_id = d.id JOIN donors dr ON d.donor_id = dr.id JOIN ngos n ON mr.ngo_id = n.id
            ORDER BY mr.id DESC
        ''').fetchall()]
        tracking = [dict(t) for t in conn.execute('''
            SELECT th.*, d.food_name, u.full_name as actor_name FROM donation_tracking_history th
            JOIN donations d ON th.donation_id = d.id LEFT JOIN users u ON th.updated_by = u.id
            ORDER BY th.id DESC LIMIT 50
        ''').fetchall()]

        return jsonify({
            "stats": stats, "status_breakdown": status_counts, "category_breakdown": category_counts,
            "users": users, "donors": donors, "ngos": ngos, "donations": donations,
            "matching_results": matches, "tracking_logs": tracking
        }), 200
    finally:
        conn.close()


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
def toggle_user_active(user_id):
    conn = get_db_connection()
    try:
        admin = _require_admin(conn)
        if not admin:
            return jsonify({"error": "Unauthorized. Admin access required."}), 401
        if user_id == admin["id"]:
            return jsonify({"error": "Administrators cannot deactivate their own account."}), 400
        target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            return jsonify({"error": "User not found."}), 404
        new_state = 0 if target["is_active"] else 1
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_state, user_id))
        conn.commit()
        return jsonify({"message": f"User {'activated' if new_state else 'deactivated'} successfully.", "is_active": new_state}), 200
    finally:
        conn.close()


@admin_bp.route("/ngos/<int:ngo_id>/verify", methods=["POST"])
def toggle_ngo_verify(ngo_id):
    conn = get_db_connection()
    try:
        if not _require_admin(conn):
            return jsonify({"error": "Unauthorized. Admin access required."}), 401
        ngo = conn.execute("SELECT * FROM ngos WHERE id = ?", (ngo_id,)).fetchone()
        if not ngo:
            return jsonify({"error": "NGO not found."}), 404
        new_ver = 0 if ngo["verified"] else 1
        conn.execute("UPDATE ngos SET verified = ? WHERE id = ?", (new_ver, ngo_id))
        conn.commit()
        return jsonify({"message": f"NGO verification updated to {'Verified' if new_ver else 'Unverified'}.", "verified": new_ver}), 200
    finally:
        conn.close()
