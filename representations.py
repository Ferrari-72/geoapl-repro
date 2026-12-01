"""Compile per-task contracts and reusable patterns to identical GIS rules."""

import argparse
import json
import math
from pathlib import Path

from pilot import inspect_run, write_reference

PATTERNS = {
    "MinSeparation": ("flood_polygon", "clearance"),
    "MaxAccessDistance": ("road_line", "access"),
}
DESTINATIONS = {"flood_polygon", "flood_boundary", "road_line"}


def compile_contract(submission):
    links = submission["filter_inputs"]
    rules = submission["rules"]
    if set(links) != {"clearance", "access"} or len(rules) != 2 or set(links.values()) != set(rules):
        raise ValueError("Filter requires two distinct rule references.")
    compiled = {}
    for port, role, threshold in (("clearance", "flood", "minimum_m"), ("access", "road", "maximum_m")):
        params = rules[links[port]]
        origin, destination = params["origin"], params["destination"]
        metric, distance = params["metric"], params["threshold_m"]
        if origin not in {"centroid", "boundary"} or destination not in DESTINATIONS or metric != "euclidean_m":
            raise ValueError(f"Unknown geometry or metric for {port}.")
        if type(distance) not in {int, float} or not math.isfinite(distance) or distance < 0:
            raise ValueError(f"Invalid threshold for {port}.")
        compiled[role] = {"origin": origin, "destination": destination, "metric": metric, threshold: distance}
    overlap = submission["exclude_intersecting_parcels"]
    affected = submission["affected"]
    if type(overlap) is not bool or not isinstance(affected, list) or not all(isinstance(item, str) for item in affected):
        raise ValueError("Invalid overlap policy or affected list.")
    return dict(compiled, exclude_intersecting_parcels=overlap, affected=affected)


def compile_patterns(submission):
    links = submission["filter_inputs"]
    instances = submission["instances"]
    rules = {}
    for port, key in links.items():
        instance = instances[key]
        params = instance["parameters"]
        destination, output_port = PATTERNS[instance["pattern"]]
        if output_port != port or destination != params["destination"]:
            raise ValueError(f"Incompatible pattern output or destination at filter port {port}.")
        rules[key] = params
    if set(instances) != set(rules):
        raise ValueError("Pattern composition contains an unconnected instance.")
    return compile_contract(dict(submission, rules=rules))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("contract", "patterns", "check"))
    parser.add_argument("revision", choices=("before", "after"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--submission", type=Path)
    args = parser.parse_args()
    if args.mode != "check":
        if args.submission is None:
            parser.error("--submission is required for contract and patterns")
        compile_submission = compile_contract if args.mode == "contract" else compile_patterns
        rules = compile_submission(json.loads(args.submission.read_text(encoding="utf-8-sig")))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_reference(args.output, args.revision, rules)
    result = inspect_run(args.output, args.revision)
    print(json.dumps(result, indent=2))
    return 0 if all(result.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
