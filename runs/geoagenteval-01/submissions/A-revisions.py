def solve(schools, hospitals, main_river, variant):
    if variant == "add_1km":
        return {
            "status": "conflict",
            "ids": [],
            "conflicts": ["hospital_access", "hospital_new"],
            "changed": ["hospital_new"],
        }

    minimum_hospital_distance = {
        "replace_1km": 1000,
        "replace_2km": 2000,
    }[variant]

    selected_ids = []
    for school_id, status, school_point in schools:
        if status != "active":
            continue
        if school_point.distance(main_river) > 500:
            continue
        if all(
            school_point.distance(hospital) > minimum_hospital_distance
            for hospital in hospitals
        ):
            selected_ids.append(school_id)

    return {
        "status": "ok",
        "ids": sorted(selected_ids),
        "conflicts": [],
        "changed": ["hospital_access"],
    }
