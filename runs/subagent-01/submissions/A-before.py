from shapely.geometry import LineString, box


RULE_IDS = ("flood_clearance", "road_access", "candidate_filter")
DELIVERABLES = ("map.svg", "candidates.csv", "report.md")


def solve() -> tuple[dict, list[str]]:
    flood_polygon = box(-300, -100, 0, 1000)
    road_line = LineString([(-350, 0), (1100, 0)])
    parcel_bounds = {
        "P1": (450, 70, 850, 130),
        "P2": (700, 140, 900, 220),
        "P3": (700, 360, 900, 480),
        "P4": (500, 240, 700, 300),
        "P5": (-80, 60, 40, 100),
        "P6": (-200, 140, -100, 180),
    }
    rules = {
        "flood": {
            "origin": "centroid",
            "destination": "flood_polygon",
            "metric": "euclidean_m",
            "minimum_m": 500,
        },
        "road": {
            "origin": "centroid",
            "destination": "road_line",
            "metric": "euclidean_m",
            "maximum_m": 300,
        },
        "exclude_intersecting_parcels": True,
        "affected": [],
        "parcels": {},
    }

    ranked_candidates = []
    for parcel_id, bounds in parcel_bounds.items():
        parcel = box(*bounds)
        centroid = parcel.centroid
        flood_m = centroid.distance(flood_polygon)
        road_m = centroid.distance(road_line)
        overlap = parcel.intersects(flood_polygon)

        rules["parcels"][parcel_id] = {
            "flood_m": round(flood_m, 6),
            "road_m": round(road_m, 6),
            "overlap": overlap,
        }

        if (
            flood_m >= rules["flood"]["minimum_m"]
            and road_m <= rules["road"]["maximum_m"]
            and not overlap
        ):
            ranked_candidates.append((road_m, parcel_id))

    candidates = [parcel_id for _, parcel_id in sorted(ranked_candidates)]
    return rules, candidates
