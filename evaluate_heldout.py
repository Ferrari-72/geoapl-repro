"""Evaluate frozen model submissions and composition-checker controls."""

import argparse
import itertools
import json
from pathlib import Path

PATTERNS = {
    "NearAny": ("min", "le"),
    "NearEvery": ("max", "le"),
    "BeyondEvery": ("min", "gt"),
    "BeyondAny": ("max", "gt"),
}
DOMAINS = (("boundary", "air"), ("gate", "air"), ("gate", "road"))


def distance_order():
    """Build known weak inequalities, then compute their transitive closure."""
    edges = set()
    expressions = [(origin, group, metric, reduction)
                   for (origin, metric), group, reduction
                   in itertools.product(DOMAINS, ("H", "P"), ("min", "max"))]
    for origin, group, metric, reduction in expressions:
        expr = (origin, group, metric, reduction)
        edges.add((expr, expr))
        if reduction == "min":
            edges.add((expr, (origin, group, metric, "max")))
            if group == "H":
                edges.add((expr, (origin, "P", metric, reduction)))
        if group == "P" and reduction == "max":
            edges.add((expr, (origin, "H", metric, reduction)))
        if (origin, metric) == ("boundary", "air"):
            edges.add((expr, ("gate", group, "air", reduction)))
        if (origin, metric) == ("gate", "air"):
            edges.add((expr, ("gate", group, "road", reduction)))
    for intermediate in expressions:
        for smaller, larger in itertools.product(expressions, repeat=2):
            if (smaller, intermediate) in edges and (intermediate, larger) in edges:
                edges.add((smaller, larger))
    return edges


ORDER = distance_order()


def find_conflicts(rules):
    conflicts = set()
    for (left_id, left), (right_id, right) in itertools.permutations(enumerate(rules, 1), 2):
        if left[4] == "gt" and right[4] == "le" and left[5] >= right[5] and (left[:4], right[:4]) in ORDER:
            conflicts.update((f"R{left_id}", f"R{right_id}"))
    return conflicts


def measure(entry, rule):
    origin, group, metric, reduction, _, _ = rule
    air, road, *boundary = entry
    distances = {
        ("gate", "air"): air,
        ("gate", "road"): road,
        ("boundary", "air"): boundary[0] if boundary else air,
    }[origin, metric]
    selected = distances[:1] if group == "P" else distances
    return (min if reduction == "min" else max)(selected)


def fixture_candidates(fixture, rules):
    identifiers = []
    for index, row in enumerate(fixture, start=1):
        comparisons = []
        for rule in rules:
            distance = measure(row, rule)
            comparisons.append(distance <= rule[5] if rule[4] == "le" else distance > rule[5])
        if all(comparisons):
            identifiers.append(index)
    return identifiers


def parse_rule(specification, arm):
    parts = specification.split(",")
    if arm == "B":
        origin, group, metric, reduction, comparison, threshold = parts
    else:
        pattern, origin, group, metric, threshold = parts
        reduction, comparison = PATTERNS[pattern]
    if ((origin, metric) not in DOMAINS or group not in {"H", "P"}
            or reduction not in {"min", "max"} or comparison not in {"le", "gt"}):
        raise ValueError(f"Invalid rule: {specification}")
    return origin, group, metric, reduction, comparison, int(threshold)


def parse_ids(field):
    return set() if field == "-" else set(field.split(","))


def parse_submission(path, arm):
    submission = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("```"):
            continue
        identifier, status, conflicts, changed, first, second = line.split("|")
        if identifier in submission or status not in {"0", "1"}:
            raise ValueError(f"Invalid or duplicate case in {path.name}: {line}")
        submission[identifier] = {
            "status": "conflict" if status == "1" else "ok",
            "conflicts": parse_ids(conflicts),
            "changed": parse_ids(changed),
            "rules": [parse_rule(first, arm), parse_rule(second, arm)],
        }
    return submission


def score_case(case, answer):
    truth = case["status"]
    gold_rules = [tuple(rule) for rule in case["rules"]]
    gold_conflicts = {"R1", "R2"} if truth == "conflict" else set()
    fixture = case["fixture"]
    expected_candidates = case.get("eligible")
    if fixture and fixture_candidates(fixture, gold_rules) != expected_candidates:
        raise ValueError(f"Independent fixture expectation failed: {case['id']}")
    checked = find_conflicts(answer["rules"])
    checked_status = "conflict" if checked else "ok"
    # Fail closed when the checker proves a contradiction; otherwise preserve the model decision.
    runtime_status = checked_status if checked else answer["status"]
    runtime_conflicts = checked if checked else answer["conflicts"]
    raw = {
        "status": answer["status"] == truth,
        "conflict_ids": answer["conflicts"] == gold_conflicts,
        "change_scope": answer["changed"] == set(case["changed"]),
        "rule_semantics": answer["rules"] == gold_rules,
        "candidates": fixture_candidates(fixture, answer["rules"]) == expected_candidates if fixture else None,
    }
    override = runtime_status != answer["status"] or runtime_conflicts != answer["conflicts"]
    mutated_status = "ok" if gold_conflicts else "conflict"
    return {
        "case": case["id"], "truth": truth, "model_status": answer["status"],
        "reported_conflicts": sorted(answer["conflicts"]), "rules": answer["rules"],
        "checker_conflicts": sorted(checked), "checker_intervened": override,
        "raw": raw,
        "with_checker_correct": runtime_status == truth and runtime_conflicts == gold_conflicts,
        "diagnostic_flipped_label": {
            "raw_status": mutated_status, "checker_finds_proof": bool(checked),
            "checker_proof_correct": checked == gold_conflicts,
            "accepted_model_status_after_fail_closed": checked_status if checked else mutated_status,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    cases = json.loads((args.run / "frozen-cases.json").read_text(encoding="utf-8-sig"))
    results = {}
    for path in sorted((args.run / "submissions").glob("*.txt")):
        answers = parse_submission(path, path.name[0])
        if set(answers) != {case["id"] for case in cases}:
            raise ValueError(f"Case coverage mismatch for {path.name}")
        results[path.stem] = [score_case(case, answers[case["id"]]) for case in cases]
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
