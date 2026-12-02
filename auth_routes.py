from flask import Blueprint, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _validate_coords(lat, lon):
    try:
        lat_f = float(lat)
        lon_f = float(lon)
        if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
            return None, None
        return lat_f, lon_f
    except (TypeError, ValueError):
        return None, None


@auth_bp.route("/register/donor", methods=["POST"])
def register_donor():
    data = request.get_json(silent=True) or {}
    required = ["full_name", "email", "password", "organization_name", "address", "city", "latitude", "longitude"]
    missing = [f for f in required if not str(data.get(f, "")).strip()]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    email = data["email"].strip().lower()
    if "@" not in email:
        return jsonify({"error": "Invalid email address."}), 400
    if len(data["password"]) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    lat, lon = _validate_coords(data["latitude"], data["longitude"])
    if lat is None:
        return jsonify({"error": "Valid latitude (-90 to 90) and longitude (-180 to 180) are required."}), 400

    conn = get_db_connection()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "An account with this email already exists."}), 409

        cur = conn.cursor()
        cur.execute('''
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active)
            VALUES (?, ?, ?, 'donor', ?, 1)
        ''', (data["full_name"].strip(), email, generate_password_hash(data["password"]), str(data.get("phone", "")).strip()))
        user_id = cur.lastrowid

        cur.execute('''
            INSERT INTO donors (user_id, organization_name, donor_type, address, city, latitude, longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, data["organization_name"].strip(), str(data.get("donor_type", "Restaurant")).strip(),
              data["address"].strip(), data["city"].strip(), lat, lon))
        donor_id = cur.lastrowid
        conn.commit()

        session["user_id"] = user_id
        session["role"] = "donor"

        return jsonify({
            "message": "Donor registered successfully.",
            "user": {"id": user_id, "full_name": data["full_name"].strip(), "email": email, "role": "donor", "donor_id": donor_id}
        }), 201
    finally:
        conn.close()


@auth_bp.route("/register/ngo", methods=["POST"])
def register_ngo():
    data = request.get_json(silent=True) or {}
    required = [
        "full_name", "email", "password", "ngo_name", "address", "city",
        "service_area_km", "latitude", "longitude", "food_preference",
        "max_capacity", "available_volunteers"
    ]
    missing = [f for f in required if not str(data.get(f, "")).strip()]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    email = data["email"].strip().lower()
    if "@" not in email:
        return jsonify({"error": "Invalid email address."}), 400
    if len(data["password"]) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    lat, lon = _validate_coords(data["latitude"], data["longitude"])
    if lat is None:
        return jsonify({"error": "Valid latitude and longitude coordinates are required."}), 400

    pref = data["food_preference"].strip()
    if pref not in ("Vegetarian", "Non-Vegetarian", "Both"):
        return jsonify({"error": "Food preference must be Vegetarian, Non-Vegetarian, or Both."}), 400

    try:
        service_area = float(data["service_area_km"])
        max_cap = int(data["max_capacity"])
        volunteers = int(data["available_volunteers"])
        if service_area <= 0 or max_cap <= 0 or volunteers < 0:
            raise ValueError()
    except ValueError:
        return jsonify({"error": "Service area, capacity, and volunteers must be valid positive numbers."}), 400

    conn = get_db_connection()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "An account with this email already exists."}), 409

        cur = conn.cursor()
        cur.execute('''
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active)
            VALUES (?, ?, ?, 'ngo', ?, 1)
        ''', (data["full_name"].strip(), email, generate_password_hash(data["password"]), str(data.get("phone", "")).strip()))
        user_id = cur.lastrowid

        cur.execute('''
            INSERT INTO ngos (
                user_id, ngo_name, registration_number, address, city,
                service_area_km, latitude, longitude, food_preference,
                max_capacity, current_load, available_volunteers, verified
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1)
        ''', (user_id, data["ngo_name"].strip(), str(data.get("registration_number", "")).strip(),
              data["address"].strip(), data["city"].strip(), service_area, lat, lon, pref, max_cap, volunteers))
        ngo_id = cur.lastrowid
        conn.commit()

        session["user_id"] = user_id
        session["role"] = "ngo"

        return jsonify({
            "message": "NGO registered successfully.",
            "user": {"id": user_id, "full_name": data["full_name"].strip(), "email": email, "role": "ngo", "ngo_id": ngo_id}
        }), 201
    finally:
        conn.close()


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    conn = get_db_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid email or password."}), 401
        if not user["is_active"]:
            return jsonify({"error": "This account has been deactivated by an administrator."}), 403

        session["user_id"] = user["id"]
        session["role"] = user["role"]

        profile = None
        if user["role"] == "donor":
            row = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user["id"],)).fetchone()
            profile = dict(row) if row else None
        elif user["role"] == "ngo":
            row = conn.execute("SELECT * FROM ngos WHERE user_id = ?", (user["id"],)).fetchone()
            profile = dict(row) if row else None

        return jsonify({
            "message": "Login successful.",
            "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"],
                     "role": user["role"], "phone": user["phone"], "profile": profile}
        }), 200
    finally:
        conn.close()


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
def current_user():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"authenticated": False}), 200

    conn = get_db_connection()
    try:
        user = conn.execute("SELECT id, full_name, email, role, phone, is_active FROM users WHERE id = ?", (uid,)).fetchone()
        if not user or not user["is_active"]:
            session.clear()
            return jsonify({"authenticated": False}), 200

        profile = None
        if user["role"] == "donor":
            row = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user["id"],)).fetchone()
            profile = dict(row) if row else None
        elif user["role"] == "ngo":
            row = conn.execute("SELECT * FROM ngos WHERE user_id = ?", (user["id"],)).fetchone()
            profile = dict(row) if row else None

        return jsonify({
            "authenticated": True,
            "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"],
                     "role": user["role"], "phone": user["phone"], "profile": profile}
        }), 200
    finally:
        conn.close()
