"""Score frozen school-screening submissions on the original and counterexample data."""

import argparse
import itertools
import json
import re
import runpy
from pathlib import Path

from shapely import from_wkt
from shapely.geometry import LineString, Point

VARIANTS = ("before", "replace_1km", "add_1km", "replace_2km")
PATTERNS = {
    "WithinDistanceOfFeature": ("single", "le"),
    "WithinDistanceOfAnyFeature": ("min", "le"),
    "BeyondDistanceOfEveryFeature": ("min", "gt"),
}
MODEL_IDS = {"A": "gpt-6.2-sol", "B": "gpt-6.2-sol", "C": "gpt-6.2-sol"}
CONFLICT = ["hospital_access", "hospital_new"]


def load_world(sql):
    def records(table):
        match = r"INSERT INTO " + table + r" VALUES \((\d+),\s*(.*?)ST_GeomFromText\('([^']+)',\s*32643\)\);"
        return [
            (int(identifier), fields, from_wkt(wkt))
            for identifier, fields, wkt in re.findall(match, sql)
        ]

    schools = []
    for identifier, fields, geometry in records("schools_current"):
        status = re.findall("'([^']*)'", fields)[-1]
        schools.append((identifier, status, geometry))
    hospitals = [geometry for _, _, geometry in records("hospitals")]
    river = next(geometry for _, fields, geometry in records("rivers") if "'Main River'" in fields)
    if not schools or not hospitals:
        raise ValueError("Original GIS inputs did not parse.")
    return schools, hospitals, river


def normalize_patterns(instances):
    rules = []
    for item in instances:
        name = item["pattern"]
        params = item["parameters"]
        if name == "FieldEquals":
            rule = dict(params, op="eq")
        else:
            reduction, comparison = PATTERNS[name]
            rule = dict(params, reduction=reduction, op=comparison)
        rules.append(dict(rule, id=item["id"]))
    return rules


def rule_key(rule):
    return tuple(rule.get(field) for field in ("origin", "target", "metric", "reduction"))


def conflicts_in_patterns(rules):
    conflicts = set()
    for first, second in itertools.combinations(rules, 2):
        bounds = {first["op"]: first, second["op"]: second}
        if bounds.keys() == {"gt", "le"} and rule_key(first) == rule_key(second):
            if bounds["gt"]["threshold_m"] >= bounds["le"]["threshold_m"]:
                conflicts.update((first["id"], second["id"]))
    return sorted(conflicts)


def evaluate_rules(rules, world):
    schools, hospitals, river = world

    def applies(rule, status, point):
        if rule["op"] == "eq" and rule["field"] == "status":
            return status == rule["value"]
        if rule["origin"] != "school_point" or rule["metric"] != "euclidean_m":
            raise ValueError("Unsupported origin or metric")
        targets = {"main_river": [river], "hospitals": hospitals}[rule["target"]]
        distances = [round(point.distance(target), 9) for target in targets]
        reduction = rule["reduction"]
        if reduction == "single" and len(distances) == 1:
            distance = distances[0]
        else:
            distance = {"min": min, "max": max}[reduction](distances)
        threshold = rule["threshold_m"]
        if rule["op"] == "le":
            return distance <= threshold
        if rule["op"] == "gt":
            return distance > threshold
        raise ValueError("Unknown distance comparison")

    return sorted(
        identifier for identifier, status, point in schools
        if all(applies(rule, status, point) for rule in rules)
    )


def expected_rules(variant):
    def spatial(identifier, target, reduction, comparison, threshold):
        return {
            "id": identifier, "origin": "school_point", "target": target,
            "metric": "euclidean_m", "reduction": reduction, "op": comparison, "threshold_m": threshold,
        }

    rules = [
        {"id": "school_status", "field": "status", "op": "eq", "value": "active"},
        spatial("river_clearance", "main_river", "single", "le", 500),
    ]
    if variant in {"before", "add_1km"}:
        rules.append(spatial("hospital_access", "hospitals", "min", "le", 1000))
    if variant == "add_1km":
        rules.append(spatial("hospital_new", "hospitals", "min", "gt", 1000))
    if variant.startswith("replace"):
        rules.append(spatial("hospital_access", "hospitals", "min", "gt",
                             1000 if variant == "replace_1km" else 2000))
    return sorted(rules, key=lambda rule: rule["id"])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    run = args.run
    original = load_world((run / "upstream-seed.sql").read_text(encoding="utf-8-sig"))
    synthetic = (
        [(101, "active", Point(0, 0)), (102, "active", Point(500, 0)),
         (103, "active", Point(0, 2000)), (104, "active", Point(0, 1400)),
         (105, "active", Point(501, 0)), (106, "closed", Point(0, 0))],
        [Point(1000, 0), Point(5000, 0)],
        LineString([(0, -5000), (0, 5000)]),
    )
    worlds = {"original": original, "counterexample": synthetic}
    expected_ids = {
        "original": dict(zip(VARIANTS, ([1, 6, 7], [19], [], []))),
        "counterexample": dict(zip(VARIANTS, ([101, 102], [103, 104], [], [103]))),
    }
    output = []
    submissions = run / "submissions"
    for arm in "ABC":
        first = submissions / f"{arm}-before"
        revisions = submissions / f"{arm}-revisions"
        if arm == "A":
            initial = runpy.run_path(str(first.with_suffix(".py")))["solve"]
            revised = runpy.run_path(str(revisions.with_suffix(".py")))["solve"]
        else:
            initial = read_json(first.with_suffix(".json"))
            revised = read_json(revisions.with_suffix(".json"))
        for variant in VARIANTS:
            expected_conflicts = CONFLICT if variant == "add_1km" else []
            expected_status = "conflict" if expected_conflicts else "ok"
            expected_changed = [] if variant == "before" else [
                "hospital_new" if variant == "add_1km" else "hospital_access"
            ]
            if arm == "A":
                actual = {
                    name: initial(*world) if variant == "before" else revised(*world, variant)
                    for name, world in worlds.items()
                }
                declared = actual["original"]
                normalized_ok = None
                compiler_conflicts = None
            else:
                declared = initial if variant == "before" else revised[variant]
                rules = declared["rules"] if arm == "B" else normalize_patterns(declared["instances"])
                normalized_ok = sorted(rules, key=lambda rule: rule["id"]) == expected_rules(variant)
                compiler_conflicts = conflicts_in_patterns(rules) if arm == "C" else None
                actual = {name: dict(declared, ids=evaluate_rules(rules, world))
                          for name, world in worlds.items()}

            checks = {
                "status": all(result["status"] == expected_status for result in actual.values()),
                "conflicts": all(sorted(result["conflicts"]) == expected_conflicts for result in actual.values()),
                "declared_scope": all(result["changed"] == expected_changed for result in actual.values()),
                "original_ids": actual["original"]["ids"] == expected_ids["original"][variant],
                "counterexample_ids": actual["counterexample"]["ids"] == expected_ids["counterexample"][variant],
                "normalized_rules": normalized_ok,
                "pattern_checker": compiler_conflicts == expected_conflicts if arm == "C" else None,
            }
            output.append({
                "arm": arm, "variant": variant, "status": declared["status"],
                "declared_conflicts": declared["conflicts"], "pattern_conflicts": compiler_conflicts,
                "candidate_ids": {name: item["ids"] for name, item in actual.items()},
                "checks": checks,
            })
    ledger = {"model_ids": MODEL_IDS, "reasoning_effort": "medium",
              "seed_commit": "3da32ce6eb13dac8e0ac263e1e9830da67b8a56b", "results": output}
    print(json.dumps(ledger, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
