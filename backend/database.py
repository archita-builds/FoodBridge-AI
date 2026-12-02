import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(BASE_DIR, "database")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.environ.get("FOODBRIDGE_DB_PATH", os.path.join(DB_DIR, "foodbridge.db"))


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('donor', 'ngo', 'admin')),
            phone TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            organization_name TEXT NOT NULL,
            donor_type TEXT NOT NULL DEFAULT 'Restaurant',
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ngos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            ngo_name TEXT NOT NULL,
            registration_number TEXT,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            service_area_km REAL NOT NULL DEFAULT 15.0,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            food_preference TEXT NOT NULL DEFAULT 'Both' CHECK(food_preference IN ('Vegetarian', 'Non-Vegetarian', 'Both')),
            max_capacity INTEGER NOT NULL DEFAULT 100,
            current_load INTEGER NOT NULL DEFAULT 0,
            available_volunteers INTEGER NOT NULL DEFAULT 5,
            verified INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            description TEXT,
            quantity_meals INTEGER NOT NULL CHECK(quantity_meals > 0),
            allocated_meals INTEGER NOT NULL DEFAULT 0,
            food_category TEXT NOT NULL CHECK(food_category IN ('Vegetarian', 'Non-Vegetarian')),
            preparation_time TEXT NOT NULL,
            expiry_time TEXT NOT NULL,
            pickup_address TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Matched', 'Accepted', 'Collected', 'Delivered', 'Cancelled')),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS matching_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donation_id INTEGER NOT NULL,
            ngo_id INTEGER NOT NULL,
            allocated_meals INTEGER NOT NULL CHECK(allocated_meals > 0),
            distance_km REAL NOT NULL,
            match_score REAL NOT NULL,
            score_breakdown TEXT,
            decision_status TEXT NOT NULL DEFAULT 'Proposed' CHECK(decision_status IN ('Proposed', 'Accepted', 'Rejected', 'Collected', 'Delivered')),
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (donation_id) REFERENCES donations(id) ON DELETE CASCADE,
            FOREIGN KEY (ngo_id) REFERENCES ngos(id) ON DELETE CASCADE
        );
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS donation_tracking_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donation_id INTEGER NOT NULL,
            matching_id INTEGER,
            status TEXT NOT NULL,
            notes TEXT,
            updated_by INTEGER,
            timestamp TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (donation_id) REFERENCES donations(id) ON DELETE CASCADE,
            FOREIGN KEY (matching_id) REFERENCES matching_results(id) ON DELETE SET NULL,
            FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL
        );
    ''')

    conn.commit()
    conn.close()
