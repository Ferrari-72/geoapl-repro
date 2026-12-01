import json
import unittest
from pathlib import Path

from evaluate_workflow import candidate_ids, conflicting_pairs, expected_invalidation

CASES = json.loads(
    (Path(__file__).resolve().parent / "runs/workflow-01/frozen-cases.json").read_text(encoding="utf-8-sig")
)


def rules_for(case):
    return {
        f"R{index}": (scope, tuple(rule))
        for index, (scope, *rule) in enumerate(case["rules"], 1)
    }


class WorkflowControls(unittest.TestCase):
    def test_globalizing_the_local_edit_invalidates_the_south_branch(self):
        case = CASES[0]
        rules = rules_for(case)
        self.assertEqual(conflicting_pairs(rules), {"N": [["R1", "R2"]], "S": []})
        self.assertEqual(candidate_ids(rules, case["fixture"]), ["S1"])
        rules["R2"] = ("both", rules["R2"][1])
        self.assertEqual(conflicting_pairs(rules), {"N": [["R1", "R2"]], "S": [["R1", "R2"]]})
        self.assertEqual(candidate_ids(rules, case["fixture"]), [])
        self.assertIn("map_S", expected_invalidation(rules, ["R2"]))

    def test_altering_the_shared_measure_changes_unrelated_candidates(self):
        case = CASES[1]
        rules = rules_for(case)
        self.assertEqual(candidate_ids(rules, case["fixture"]), ["N1", "S1"])
        rules["R3"] = ("S", ("boundary", "P", "air", "min", "le", 900))
        self.assertEqual(candidate_ids(rules, case["fixture"]), ["N1", "S1", "S2"])
        self.assertEqual(conflicting_pairs(rules), {"N": [], "S": []})


if __name__ == "__main__":
    unittest.main()
