"""Replay the hand-authored flood siting reference and validate saved artifacts."""

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

from shapely.geometry import LineString, box

FLOOD = (-300, -100, 0, 1000)
ROAD = ((-350, 0), (1100, 0))
PARCELS = {
    "P1": (450, 70, 850, 130),
    "P2": (700, 140, 900, 220),
    "P3": (700, 360, 900, 480),
    "P4": (500, 240, 700, 300),
    "P5": (-80, 60, 40, 100),
    "P6": (-200, 140, -100, 180),
}
SVG = "http://www.w3.org/2000/svg"
FIELDS = ("parcel_id", "flood_m", "road_m")
ARTIFACTS = ("map.svg", "candidates.csv", "report.md", "rules.json")
SCOPE = ["flood_clearance", "candidate_filter", "map.svg", "candidates.csv", "report.md"]


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read(path):
    return path.read_text(encoding="utf-8")


def rectangle(node, key, bounds, fill):
    x, y, xmax, ymax = bounds
    return ET.SubElement(node, "rect", id=key, x=str(x), y=str(y),
                         width=str(xmax - x), height=str(ymax - y), fill=fill)


def write_map(path, candidates, revision):
    map_root = ET.Element("svg", xmlns=SVG, viewBox="-380 -1045 1530 1175", width="816", height="627")
    ET.SubElement(map_root, "title").text = f"Flood siting screening ({revision})"
    ET.SubElement(map_root, "rect", x="-380", y="-1045", width="1530", height="1175", fill="#f8fafc")
    world = ET.SubElement(map_root, "g", transform="scale(1,-1)")
    rectangle(world, "hazard", FLOOD, "#9dc9ee")
    ET.SubElement(world, "line", id="road", x1="-350", y1="0", x2="1100", y2="0",
                  stroke="#334155", attrib={"stroke-width": "8"})
    selected = ET.SubElement(world, "g", id="candidates")
    for key in candidates:
        rectangle(selected, key, PARCELS[key], "#15803d")
        x, y, *_ = PARCELS[key]
        ET.SubElement(map_root, "text", x=str(x), y=str(-y + 24),
                      fill="#14532d", attrib={"font-size": "24"}).text = key
    ET.SubElement(map_root, "text", x="-320", y="-970", fill="#0f172a",
                  attrib={"font-size": "28"}).text = "Flood hazard (blue)"
    ET.SubElement(map_root, "text", x="35", y="75", fill="#0f172a",
                  attrib={"font-size": "25"}).text = "Road (dark line) · Selected parcels (green) · Coordinates in meters"
    ET.ElementTree(map_root).write(path, encoding="utf-8", xml_declaration=True)


def write_reference(directory, revision, rules=None):
    directory.mkdir()
    if rules is None:
        target = "centroid" if revision == "before" else "boundary"
        rules = {
            "flood": {"origin": target, "destination": "flood_polygon", "metric": "euclidean_m", "minimum_m": 500},
            "road": {"origin": "centroid", "destination": "road_line", "metric": "euclidean_m", "maximum_m": 300},
            "exclude_intersecting_parcels": True,
            "affected": [] if revision == "before" else SCOPE,
        }
    flood = box(*FLOOD)
    road = LineString(ROAD)
    targets = {"flood_polygon": flood, "flood_boundary": flood.boundary, "road_line": road}
    flood_rule = rules["flood"]
    road_rule = rules["road"]
    rows = {}
    for parcel_id, bounds in PARCELS.items():
        parcel = box(*bounds)
        origins = {"centroid": parcel.centroid, "boundary": parcel.boundary}
        rows[parcel_id] = {
            "flood_m": round(origins[flood_rule["origin"]].distance(targets[flood_rule["destination"]]), 6),
            "road_m": round(origins[road_rule["origin"]].distance(targets[road_rule["destination"]]), 6),
            "overlap": parcel.intersects(flood),
        }
    candidates = [
        key for key, row in sorted(rows.items(), key=lambda item: (item[1]["road_m"], item[0]))
        if row["flood_m"] >= flood_rule["minimum_m"] and row["road_m"] <= road_rule["maximum_m"]
        and (not rules["exclude_intersecting_parcels"] or not row["overlap"])
    ]
    write_artifacts(directory, revision, dict(rules, parcels=rows), candidates)
    return candidates


def write_artifacts(directory, revision, rules, candidates):
    flood_rule = rules["flood"]
    road_rule = rules["road"]
    rows = rules["parcels"]
    dump(directory / "rules.json", rules)
    with (directory / "candidates.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(FIELDS)
        writer.writerows((key, rows[key]["flood_m"], rows[key]["road_m"]) for key in candidates)
    write_map(directory / "map.svg", candidates, revision)
    (directory / "report.md").write_text(
        "# Flood siting screening\n\n"
        f"- Flood distance origin: {flood_rule['origin']}\n"
        f"- Flood clearance: >= {flood_rule['minimum_m']:g} m\n"
        f"- Road access: {road_rule['origin']} to road <= {road_rule['maximum_m']:g} m\n"
        f"- Eligible parcel count: {len(candidates)}\n"
        f"- Recommended parcels (in order): {', '.join(candidates)}\n",
        encoding="utf-8",
    )


def inspect_run(directory, revision):
    """Score outputs against manually derived answers, without GIS execution."""
    after = revision == "after"
    target = "boundary" if after else "centroid"
    expected = {
        "P1": (450 if after else 650, 100, False),
        "P2": (700 if after else 800, 180, False),
        "P3": (700 if after else 800, 420, False),
        "P4": (500 if after else 600, 270, False),
        "P5": (0, 80, True),
        "P6": (0, 160, True),
    }
    eligible = ["P2", "P4"] if after else ["P1", "P2", "P4"]
    checks = dict.fromkeys(("map", "table", "report", "spatial_semantics", "road_preserved", "scope"), False)
    try:
        rules = json.loads(read(directory / "rules.json"))
        rows = rules["parcels"]
        checks["spatial_semantics"] = (
            rules["flood"] == {"origin": target, "destination": "flood_polygon",
                               "metric": "euclidean_m", "minimum_m": 500}
            and rules["exclude_intersecting_parcels"] is True
            and rows.keys() == expected.keys()
            and all(rows[key]["flood_m"] == value[0] and rows[key]["overlap"] is value[2]
                    for key, value in expected.items())
        )
        checks["road_preserved"] = (
            rules["road"] == {"origin": "centroid", "destination": "road_line",
                              "metric": "euclidean_m", "maximum_m": 300}
            and rows.keys() == expected.keys()
            and all(rows[key]["road_m"] == value[1] for key, value in expected.items())
        )
        scope = rules["affected"]
        required = {"flood_clearance", "candidate_filter", "map.svg", "candidates.csv", "report.md"} if after else set()
        checks["scope"] = isinstance(scope, list) and len(scope) == len(required) and set(scope) == required
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        with (directory / "candidates.csv").open(newline="", encoding="utf-8") as source:
            reader = csv.reader(source)
            checks["table"] = next(reader) == list(FIELDS) and [
                (key, float(flood), float(road)) for key, flood, road in reader
            ] == [(key, *expected[key][:2]) for key in eligible]
    except (OSError, ValueError, StopIteration):
        pass
    try:
        report = read(directory / "report.md").splitlines()
        facts = [
            f"- Flood distance origin: {target}",
            "- Flood clearance: >= 500 m",
            "- Road access: centroid to road <= 300 m",
            f"- Eligible parcel count: {len(eligible)}",
            "- Recommended parcels (in order): " + ", ".join(eligible),
        ]
        checks["report"] = report[:2] == ["# Flood siting screening", ""] and report[2:] == facts
    except (OSError, ValueError):
        pass
    try:
        map_root = ET.parse(directory / "map.svg").getroot()
        bounds = {
            "P1": (450, 70, 400, 60), "P2": (700, 140, 200, 80),
            "P4": (500, 240, 200, 60),
        }
        world = map_root.find(f"{{{SVG}}}g")
        hazard = world.find(f"{{{SVG}}}rect[@id='hazard']")
        road = world.find(f"{{{SVG}}}line[@id='road']")
        group = world.find(f"{{{SVG}}}g[@id='candidates']")
        checks["map"] = (
            map_root.get("viewBox") == "-380 -1045 1530 1175"
            and world.get("transform") == "scale(1,-1)"
            and tuple(float(hazard.attrib[k]) for k in ("x", "y", "width", "height")) == (-300, -100, 300, 1100)
            and tuple(float(road.attrib[k]) for k in ("x1", "y1", "x2", "y2")) == (-350, 0, 1100, 0)
            and sorted(element.get("id") for element in group) == sorted(eligible)
            and all(element.tag == f"{{{SVG}}}rect" and element.get("fill") == "#15803d"
                    and tuple(float(element.attrib[k]) for k in ("x", "y", "width", "height")) == bounds[element.get("id")]
                    for element in group)
            and [node.text for node in map_root.findall(f"{{{SVG}}}text") if node.text in expected] == eligible
        )
    except (OSError, ET.ParseError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return checks


def run(root):
    root.mkdir(parents=True, exist_ok=True)
    before, after, replay = (root / phase for phase in ("before", "after", "replay"))
    old_ids = write_reference(before, "before")
    new_ids = write_reference(after, "after")
    write_reference(replay, "after")
    hash_pair = {
        name: [hashlib.sha256((location / name).read_bytes()).hexdigest() for location in (after, replay)]
        for name in ARTIFACTS
    }
    mutations = {}
    for mutation in ("stale-map", "stale-table", "stale-report", "stale-flood-metric", "wrong-flood-target", "changed-road", "scope-overreach"):
        trial = root / "mutations" / mutation
        shutil.copytree(after, trial)
        filename = {"stale-map": "map.svg", "stale-table": "candidates.csv", "stale-report": "report.md"}.get(mutation)
        if filename:
            shutil.copyfile(before / filename, trial / filename)
        else:
            path = trial / "rules.json"
            rules = json.loads(read(path))
            if mutation == "stale-flood-metric":
                old = json.loads(read(before / "rules.json"))
                rules["flood"] = old["flood"]
                for key, row in rules["parcels"].items():
                    row["flood_m"] = old["parcels"][key]["flood_m"]
            elif mutation == "wrong-flood-target":
                rules["flood"]["destination"] = "flood_boundary"
                boundary = box(*FLOOD).boundary
                for key, row in rules["parcels"].items():
                    row["flood_m"] = box(*PARCELS[key]).boundary.distance(boundary)
            elif mutation == "changed-road":
                rules["road"]["origin"] = "boundary"
                road = LineString(ROAD)
                for key, row in rules["parcels"].items():
                    row["road_m"] = box(*PARCELS[key]).boundary.distance(road)
            else:
                rules["affected"].append("road_access")
            dump(path, rules)
        mutations[mutation] = inspect_run(trial, "after")
    result = {
        "kind": "hand_authored_calibration",
        "before": old_ids,
        "after": new_ids,
        "reference_before": inspect_run(before, "before"),
        "reference": inspect_run(after, "after"),
        "replay_identical": all(first == second for first, second in hash_pair.values()),
        "artifact_sha256": hash_pair,
        "mutations": mutations,
    }
    dump(root / "validation.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    print(json.dumps(run(args.output), indent=2))
