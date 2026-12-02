import os
import sys
from flask import Flask, send_from_directory, jsonify

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from database import init_db, get_db_connection
from models import seed_demo_data
from routes.auth_routes import auth_bp
from routes.donor_routes import donor_bp
from routes.ngo_routes import ngo_bp
from routes.admin_routes import admin_bp

FRONTEND_DIR = os.path.join(os.path.dirname(CURRENT_DIR), "frontend")


def create_app(seed=True):
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
    app.secret_key = os.environ.get("FOODBRIDGE_SECRET_KEY", "foodbridge-ai-college-project-secret-2026")
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    init_db()
    if seed:
        seed_demo_data()

    app.register_blueprint(auth_bp)
    app.register_blueprint(donor_bp)
    app.register_blueprint(ngo_bp)
    app.register_blueprint(admin_bp)

    @app.route("/api/public/summary", methods=["GET"])
    def public_summary():
        conn = get_db_connection()
        try:
            stats = {
                "donors": conn.execute("SELECT COUNT(*) as c FROM donors").fetchone()["c"],
                "ngos": conn.execute("SELECT COUNT(*) as c FROM ngos WHERE verified = 1").fetchone()["c"],
                "donations": conn.execute("SELECT COUNT(*) as c FROM donations").fetchone()["c"],
                "meals_rescued": conn.execute("SELECT COALESCE(SUM(allocated_meals), 0) as s FROM donations").fetchone()["s"],
                "meals_delivered": conn.execute('''
                    SELECT COALESCE(SUM(allocated_meals), 0) as s
                    FROM matching_results WHERE decision_status = 'Delivered'
                ''').fetchone()["s"],
            }
            ngos = [dict(r) for r in conn.execute('''
                SELECT id, ngo_name, city, address, service_area_km, food_preference,
                       max_capacity, current_load, available_volunteers
                FROM ngos WHERE verified = 1
            ''').fetchall()]
            return jsonify({"stats": stats, "ngos": ngos}), 200
        finally:
            conn.close()

    @app.route("/")
    def serve_index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/<path:path>")
    def serve_static(path):
        full_path = os.path.join(FRONTEND_DIR, path)
        if os.path.isfile(full_path):
            return send_from_directory(FRONTEND_DIR, path)
        return send_from_directory(FRONTEND_DIR, "index.html")

    return app


if __name__ == "__main__":
    application = create_app(seed=True)
    print("FoodBridge AI running at http://127.0.0.1:5000")
    application.run(host="127.0.0.1", port=5000, debug=True)
