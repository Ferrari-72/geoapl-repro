"""Score the independent workflow revisions with a shared executable semantics."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path

from evaluate_heldout import PATTERNS, find_conflicts, measure

BRANCHES = ("N", "S")
MODELS = {"sol": "gpt-6.2-sol", "5.6": "gpt-5.6-sol"}


def decode_rules(submission, arm):
    rules = {}
    for rule_id, values in submission["rules"].items():
        if arm == "B":
            scope, *rule = values
        else:
            scope, pattern, origin, group, metric, threshold = values
            reduction, comparison = PATTERNS[pattern]
            rule = [origin, group, metric, reduction, comparison, threshold]
        if scope not in {"both", "N", "S"} or rule[4] not in {"le", "gt"}:
            raise ValueError(f"Invalid rule {rule_id}")
        rules[rule_id] = scope, tuple(rule)
    return rules


def branch_rules(rules, branch):
    return {rule_id: rule for rule_id, (scope, rule) in rules.items() if scope in {"both", branch}}


def conflicting_pairs(rules):
    return {
        branch: [
            [first_id, second_id]
            for (first_id, first), (second_id, second)
            in itertools.combinations(sorted(branch_rules(rules, branch).items()), 2)
            if find_conflicts([first, second])
        ]
        for branch in BRANCHES
    }


def candidate_ids(rules, fixture):
    selected = []
    for identifier, branch, boundary, air, road in fixture:
        eligible = True
        for rule in branch_rules(rules, branch).values():
            distance = measure([air, road, boundary], rule)
            condition = distance <= rule[5] if rule[4] == "le" else distance > rule[5]
            eligible = eligible and condition
        if eligible:
            selected.append(identifier)
    return selected


def expected_invalidation(gold_rules, changed):
    scopes = {gold_rules[rule_id][0] for rule_id in changed}
    return {"report"} | {f"{prefix}_{branch}" for branch in BRANCHES
                         if "both" in scopes or branch in scopes
                         for prefix in ("select", "map", "table")}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    responses = args.run / "submissions"
    results = []
    for case in read_json(args.run / "frozen-cases.json"):
        gold_rules = {
            f"R{index}": (scope, tuple(rule))
            for index, (scope, *rule) in enumerate(case["rules"], 1)
        }
        gold_status = "conflict" if all(case["branches"].values()) else "ok"
        downstream = expected_invalidation(gold_rules, case["changed"])
        if candidate_ids(gold_rules, case["fixture"]) != case["eligible"]:
            raise ValueError(f"Independent fixture expectation failed: {case['id']}")
        for profile, model in MODELS.items():
            for arm in "BC":
                path = responses / f"{case['id']}-{arm}-{profile}.json"
                submission = read_json(path)
                rules = decode_rules(submission, arm)
                candidates = candidate_ids(rules, case["fixture"])
                pairs = conflicting_pairs(rules)
                checker_ok = all(
                    case["branches"][branch] in pairs[branch] if case["branches"][branch]
                    else not pairs[branch]
                    for branch in BRANCHES
                )
                predictions = {key: sorted(group) for key, group in submission["branch_conflicts"].items()}
                scope = set(submission["changed"])
                raw = {
                    "rules": rules == gold_rules,
                    "preserved": all(rules.get(key) == value for key, value in gold_rules.items()
                                     if key not in case["changed"]),
                    "changed": scope == set(case["changed"]),
                    "invalidated": set(submission["invalidated"]) == downstream,
                    "branch_conflicts": predictions == case["branches"],
                    "global_status": submission["global_status"] == gold_status,
                    "candidates": candidates == case["eligible"],
                }
                actual_runtime_proof = {
                    branch: sorted(pairs[branch][0]) if pairs[branch] else predictions[branch] for branch in BRANCHES
                }
                results.append({
                    "case": case["id"], "arm": arm, "model": model, "raw": raw, "candidates": candidates,
                    "hash": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "terminal_status": submission["global_status"],
                    "reported_branch_conflicts": predictions,
                    "shared_checker_pairs": pairs, "shared_checker_correct": checker_ok,
                    "shared_checker_added_or_changed_proof": actual_runtime_proof != predictions,
                })

    print(json.dumps({"models": MODELS, "reasoning_effort": "medium", "results": results},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
