"""Replay and score the frozen submissions from the three-agent pilot."""

import argparse
import csv
import hashlib
import json
import runpy
from pathlib import Path

from pilot import ARTIFACTS, dump, inspect_run, write_artifacts, write_reference
from representations import compile_contract, compile_patterns


def evaluate(arm, revision, submission, destination):
    if arm == "A":
        rules, candidates = runpy.run_path(str(submission))["solve"]()
        destination.mkdir()
        write_artifacts(destination, revision, rules, candidates)
    else:
        compile_submission = compile_contract if arm == "B" else compile_patterns
        rules = compile_submission(json.loads(submission.read_text(encoding="utf-8-sig")))
        write_reference(destination, revision, rules)
    return inspect_run(destination, revision)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submissions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    results = []
    for revision in ("before", "after"):
        for arm in "ABC":
            pair = args.output / f"{arm}-{revision}"
            pair.mkdir()
            source = args.submissions / f"{arm}-{revision}.{('py' if arm == 'A' else 'json')}"
            scored = evaluate(arm, revision, source, pair / "first")
            replay_scores = evaluate(arm, revision, source, pair / "replay")
            artifacts = {}
            for artifact in ARTIFACTS:
                artifacts[artifact] = {
                    replay: hashlib.sha256((pair / replay / artifact).read_bytes()).hexdigest()
                    for replay in ("first", "replay")
                }
            with (pair / "first" / "candidates.csv").open(newline="", encoding="utf-8") as saved:
                candidates = [row["parcel_id"] for row in csv.DictReader(saved)]
            results.append({
                "arm": arm,
                "revision": revision,
                "submission_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "candidates": candidates,
                "checks": scored,
                "replay_checks": replay_scores,
                "replay_identical": all(h["first"] == h["replay"] for h in artifacts.values()),
                "artifact_sha256": artifacts,
            })
    dump(args.output / "scores.json", results)
    for result in results:
        print(result["arm"], result["revision"], result["candidates"],
              f"{sum(result['checks'].values())}/{len(result['checks'])}", result["replay_identical"])


if __name__ == "__main__":
    main()
