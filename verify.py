"""Replay the archived model outputs and compare scores with the saved results."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def execute(root, *arguments):
    return subprocess.run(
        [sys.executable, "-X", "utf8", *map(str, arguments)],
        cwd=root,
        check=True,
        stdout=subprocess.PIPE,
        encoding="utf-8",
    ).stdout


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def flood_summary(records):
    fields = ("arm", "revision", "candidates", "checks", "replay_checks", "replay_identical")
    return [{field: record[field] for field in fields} for record in records]


def main():
    root = Path(__file__).resolve().parent
    runs = root / "runs"
    execute(root, "-m", "unittest", "discover", "-v")
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "flood"
        flood = runs / "subagent-01"
        execute(root, "score_subagents.py", flood / "submissions", output)
        rerun = flood_summary(read_json(output / "scores.json"))
        expected = flood_summary(read_json(flood / "scores.json"))
        if rerun != expected or not all(row["replay_identical"] for row in rerun):
            raise SystemExit("Flood replay differs from the saved scores.")
        print("PASS: subagent-01")

    runs_to_replay = (
        ("score_school.py", "geoagenteval-01"),
        ("evaluate_heldout.py", "heldout-01"),
        ("evaluate_workflow.py", "workflow-01"),
    )
    for script, name in runs_to_replay:
        run = runs / name
        if json.loads(execute(root, script, run)) != read_json(run / "scores.json"):
            raise SystemExit(f"Scores differ: {name}")
        print(f"PASS: {name}")


if __name__ == "__main__":
    main()
