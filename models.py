from werkzeug.security import generate_password_hash
from database import get_db_connection


def seed_demo_data():
    conn = get_db_connection()
    cursor = conn.cursor()

    if cursor.execute("SELECT COUNT(*) as cnt FROM users").fetchone()["cnt"] > 0:
        conn.close()
        return False

    cursor.execute('''
        INSERT INTO users (full_name, email, password_hash, role, phone, is_active)
        VALUES (?, ?, ?, 'admin', ?, 1)
    ''', ("System Administrator [DEMO]", "admin@foodbridge.org", generate_password_hash("Admin@123"), "+91-9000000001"))

    donors_seed = [
        ("Aarav Sharma [DEMO]", "donor1@foodbridge.org", "Donor@123", "+91-9876543210",
         "GreenLeaf Grand Hotel [DEMO]", "Hotel", "MG Road, Bengaluru", "Bengaluru", 12.9756, 77.6066),
        ("Priya Nair [DEMO]", "donor2@foodbridge.org", "Donor@123", "+91-9876543211",
         "SpiceRoute Banquet & Events [DEMO]", "Event Organizer", "Indiranagar 100 Feet Rd, Bengaluru", "Bengaluru", 12.9784, 77.6408),
    ]
    for name, email, pwd, phone, org, dtype, addr, city, lat, lon in donors_seed:
        cursor.execute('''
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active)
            VALUES (?, ?, ?, 'donor', ?, 1)
        ''', (name, email, generate_password_hash(pwd), phone))
        uid = cursor.lastrowid
        cursor.execute('''
            INSERT INTO donors (user_id, organization_name, donor_type, address, city, latitude, longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (uid, org, dtype, addr, city, lat, lon))

    ngos_seed = [
        ("Meera Krishnan [DEMO]", "ngo1@foodbridge.org", "Ngo@123", "+91-9123456780",
         "HopePlate Community Kitchen [DEMO]", "NGO-KA-2021-001", "Ulsoor Lake Road, Bengaluru", "Bengaluru",
         15.0, 12.9817, 77.6286, "Both", 80, 10, 8),
        ("Rohan Verma [DEMO]", "ngo2@foodbridge.org", "Ngo@123", "+91-9123456781",
         "Annapurna Seva Trust [DEMO]", "NGO-KA-2020-042", "Koramangala 4th Block, Bengaluru", "Bengaluru",
         20.0, 12.9352, 77.6245, "Vegetarian", 120, 20, 12),
        ("Fatima Siddiqui [DEMO]", "ngo3@foodbridge.org", "Ngo@123", "+91-9123456782",
         "Care & Share Shelter Foundation [DEMO]", "NGO-KA-2022-089", "Jayanagar 3rd Block, Bengaluru", "Bengaluru",
         25.0, 12.9299, 77.5824, "Both", 150, 30, 10),
    ]
    for name, email, pwd, phone, nname, reg, addr, city, area, lat, lon, pref, cap, load, vol in ngos_seed:
        cursor.execute('''
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active)
            VALUES (?, ?, ?, 'ngo', ?, 1)
        ''', (name, email, generate_password_hash(pwd), phone))
        uid = cursor.lastrowid
        cursor.execute('''
            INSERT INTO ngos (
                user_id, ngo_name, registration_number, address, city,
                service_area_km, latitude, longitude, food_preference,
                max_capacity, current_load, available_volunteers, verified
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        ''', (uid, nname, reg, addr, city, area, lat, lon, pref, cap, load, vol))

    conn.commit()
    conn.close()
    return True
