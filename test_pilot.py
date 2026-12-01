import json
import tempfile
import unittest
from pathlib import Path

from pilot import inspect_run, run


class PilotTests(unittest.TestCase):
    def test_reference_run_and_mutations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary = run(root)
            self.assertEqual(summary["before"], ["P1", "P2", "P4"])
            self.assertEqual(summary["after"], ["P2", "P4"])
            self.assertTrue(summary["replay_identical"])
            self.assertTrue(all(summary["reference"].values()))
            expected = {
                "stale-map": "map",
                "stale-table": "table",
                "stale-report": "report",
                "stale-flood-metric": "spatial_semantics",
                "wrong-flood-target": "spatial_semantics",
                "changed-road": "road_preserved",
                "scope-overreach": "scope",
            }
            for mutation, failed_check in expected.items():
                with self.subTest(mutation=mutation):
                    checks = summary["mutations"][mutation]
                    self.assertFalse(checks[failed_check])
                    if mutation in {"stale-map", "stale-table", "stale-report"}:
                        self.assertEqual([key for key, value in checks.items() if not value], [failed_check])

    def test_geometry_threshold_overlap_and_traffic_are_distinct(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(root)
            rows = json.loads((root / "after" / "rules.json").read_text(encoding="utf-8"))["parcels"]
            self.assertEqual(rows["P4"]["flood_m"], 500)
            self.assertEqual(rows["P5"]["flood_m"], 0)
            self.assertEqual(rows["P6"]["flood_m"], 0)
            self.assertTrue(rows["P6"]["overlap"])
            self.assertEqual(rows["P3"]["road_m"], 420)
            self.assertTrue(all(inspect_run(root / "after", "after").values()))


if __name__ == "__main__":
    unittest.main()
