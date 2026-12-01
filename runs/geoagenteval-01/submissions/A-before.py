def solve(schools, hospitals, main_river):
    selected_ids = []

    for school_id, status, school_point in schools:
        if status != "active":
            continue
        if school_point.distance(main_river) > 500:
            continue

        nearest_hospital_distance = min(
            school_point.distance(hospital) for hospital in hospitals
        )
        if nearest_hospital_distance <= 1000:
            selected_ids.append(school_id)

    return {
        "status": "ok",
        "ids": sorted(selected_ids),
        "conflicts": [],
        "changed": [],
    }
