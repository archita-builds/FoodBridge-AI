import os
import sys
import tempfile
import pytest

tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
tmp_db.close()
os.environ["FOODBRIDGE_DB_PATH"] = tmp_db.name

BACKEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
sys.path.insert(0, BACKEND_DIR)

from app import create_app


@pytest.fixture
def client():
    app = create_app(seed=False)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_all_8_workflows(client):
    # 1. Donor registration
    r1 = client.post("/api/auth/register/donor", json={
        "full_name": "Test Donor",
        "email": "testdonor@example.com",
        "password": "Password123",
        "organization_name": "Sunrise Hotel",
        "donor_type": "Hotel",
        "address": "MG Road",
        "city": "Bengaluru",
        "latitude": 12.9756,
        "longitude": 77.6066
    })
    assert r1.status_code == 201

    # 2. NGO registration (2 NGOs with capacity 60 and 90)
    r2 = client.post("/api/auth/register/ngo", json={
        "full_name": "NGO Manager 1",
        "email": "ngo1@example.com",
        "password": "Password123",
        "ngo_name": "First Hope NGO",
        "address": "Ulsoor",
        "city": "Bengaluru",
        "service_area_km": 15,
        "latitude": 12.9817,
        "longitude": 77.6286,
        "food_preference": "Both",
        "max_capacity": 60,
        "available_volunteers": 8
    })
    assert r2.status_code == 201

    r3 = client.post("/api/auth/register/ngo", json={
        "full_name": "NGO Manager 2",
        "email": "ngo2@example.com",
        "password": "Password123",
        "ngo_name": "Second Care NGO",
        "address": "Koramangala",
        "city": "Bengaluru",
        "service_area_km": 20,
        "latitude": 12.9352,
        "longitude": 77.6245,
        "food_preference": "Vegetarian",
        "max_capacity": 90,
        "available_volunteers": 10
    })
    assert r3.status_code == 201

    # 3, 4, 5. Food donation submission + AI matching + Smart food splitting (120 meals)
    client.post("/api/auth/login", json={"email": "testdonor@example.com", "password": "Password123"})
    don = client.post("/api/donor/donations", json={
        "food_name": "Paneer Pulao Trays",
        "description": "Fresh vegetarian meal boxes",
        "quantity_meals": 120,
        "food_category": "Vegetarian",
        "preparation_time": "2026-12-02 18:00",
        "expiry_time": "2026-12-02 23:30"
    })
    assert don.status_code == 201
    ai = don.get_json()["ai_matching"]
    assert ai["is_split"] is True
    assert ai["allocated_meals"] == 120
    assert len(ai["allocations"]) == 2
    for a in ai["allocations"]:
        if a["ngo_name"] == "First Hope NGO":
            assert a["allocated_meals"] <= 60
        if a["ngo_name"] == "Second Care NGO":
            assert a["allocated_meals"] <= 90

    # 6 & 7. NGO acceptance + Donation status tracking (Accepted -> Collected -> Delivered)
    client.post("/api/auth/login", json={"email": "ngo1@example.com", "password": "Password123"})
    reqs = client.get("/api/ngo/requests").get_json()["requests"]
    assert len(reqs) == 1
    mid = reqs[0]["id"]

    assert client.post(f"/api/ngo/requests/{mid}/respond", json={"action": "accept"}).status_code == 200
    assert client.post(f"/api/ngo/requests/{mid}/status", json={"status": "Collected"}).status_code == 200
    assert client.post(f"/api/ngo/requests/{mid}/status", json={"status": "Delivered"}).status_code == 200

    # 8. Admin dashboard
    from models import seed_demo_data
    seed_demo_data()
    assert client.post("/api/auth/login", json={"email": "admin@foodbridge.org", "password": "Admin@123"}).status_code == 200
    ov = client.get("/api/admin/overview")
    assert ov.status_code == 200
    assert ov.get_json()["stats"]["total_donations"] == 1
