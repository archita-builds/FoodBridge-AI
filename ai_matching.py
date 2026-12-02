import math
import json
from datetime import datetime


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return round(r * (2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))), 2)


def compute_remaining_hours(expiry_time_str, reference_time=None):
    now = reference_time or datetime.now()
    cleaned = expiry_time_str.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            exp_dt = datetime.strptime(cleaned, fmt)
            return round((exp_dt - now).total_seconds() / 3600.0, 2)
        except ValueError:
            continue
    return 4.0


def evaluate_and_split_donation(donation, ngos, reference_time=None):
    total_meals = int(donation["quantity_meals"])
    category = donation["food_category"]
    d_lat, d_lon = float(donation["latitude"]), float(donation["longitude"])
    remaining_hours = compute_remaining_hours(donation["expiry_time"], reference_time)

    if remaining_hours <= 0:
        return {
            "engine_type": "Rule-Based AI Prototype (Weighted Multi-Criteria Scoring)",
            "remaining_hours": remaining_hours,
            "urgency_level": "Expired",
            "total_meals": total_meals,
            "allocated_meals": 0,
            "unallocated_meals": total_meals,
            "is_split": False,
            "ranked_candidates": [],
            "allocations": [],
            "message": "Food safe consumption window has expired."
        }

    urgency_level = (
        "Critical (< 2 hrs)" if remaining_hours <= 2.0
        else ("High (2 - 4 hrs)" if remaining_hours <= 4.0 else "Standard (> 4 hrs)")
    )

    candidates = []
    for ngo in ngos:
        if not ngo.get("verified", 1) or not ngo.get("is_active", 1):
            continue
        available_capacity = int(ngo["max_capacity"]) - int(ngo["current_load"])
        if available_capacity <= 0:
            continue

        pref = ngo["food_preference"]
        if pref != "Both" and pref != category:
            continue

        dist_km = haversine_km(d_lat, d_lon, ngo["latitude"], ngo["longitude"])
        service_radius = float(ngo["service_area_km"])
        if dist_km > service_radius:
            continue

        proximity_ratio = max(0.0, 1.0 - (dist_km / max(service_radius, 0.1)))
        distance_score = round(35.0 * proximity_ratio, 2)
        capacity_score = round(25.0 * min(1.0, available_capacity / max(total_meals, 1)), 2)

        volunteers = int(ngo.get("available_volunteers", 1))
        speed_factor = min(1.0, (proximity_ratio * 0.7) + (min(volunteers, 10) / 10.0) * 0.3)
        urgency_score = round(20.0 * speed_factor, 2) if remaining_hours <= 3.0 else round(14.0 + 6.0 * speed_factor, 2)
        req_score = 15.0 if pref == category else 13.0
        vol_score = round(5.0 * min(1.0, volunteers / 10.0), 2)

        total_score = round(distance_score + capacity_score + urgency_score + req_score + vol_score, 2)
        breakdown = {
            "distance_pts": distance_score,
            "capacity_pts": capacity_score,
            "urgency_pts": urgency_score,
            "requirement_pts": req_score,
            "volunteer_pts": vol_score,
            "available_capacity": available_capacity,
            "urgency_level": urgency_level
        }

        candidates.append({
            "ngo_id": ngo["id"],
            "ngo_name": ngo["ngo_name"],
            "address": ngo["address"],
            "city": ngo["city"],
            "food_preference": pref,
            "available_capacity": available_capacity,
            "available_volunteers": volunteers,
            "distance_km": dist_km,
            "match_score": total_score,
            "score_breakdown": breakdown
        })

    candidates.sort(key=lambda x: (-x["match_score"], x["distance_km"]))

    remaining_to_allocate = total_meals
    allocations = []

    for rank_idx, cand in enumerate(candidates, start=1):
        cand["rank"] = rank_idx
        if remaining_to_allocate <= 0:
            cand["allocated_meals"] = 0
            continue
        alloc = min(remaining_to_allocate, cand["available_capacity"])
        if alloc > 0:
            cand["allocated_meals"] = alloc
            remaining_to_allocate -= alloc
            allocations.append({
                "ngo_id": cand["ngo_id"],
                "ngo_name": cand["ngo_name"],
                "allocated_meals": alloc,
                "distance_km": cand["distance_km"],
                "match_score": cand["match_score"],
                "score_breakdown": json.dumps(cand["score_breakdown"])
            })

    return {
        "engine_type": "Rule-Based AI Prototype (Weighted Multi-Criteria Scoring)",
        "remaining_hours": remaining_hours,
        "urgency_level": urgency_level,
        "total_meals": total_meals,
        "allocated_meals": total_meals - remaining_to_allocate,
        "unallocated_meals": remaining_to_allocate,
        "is_split": len(allocations) > 1,
        "ranked_candidates": candidates,
        "allocations": allocations
    }
