import unittest

from evaluate_heldout import find_conflicts


class CompositionChecks(unittest.TestCase):
    def test_road_upper_bound_conflicts_with_equal_air_lower_bound(self):
        rules = [("gate", "H", "air", "min", "gt", 900),
                 ("gate", "H", "road", "min", "le", 900)]
        self.assertEqual(find_conflicts(rules), {"R1", "R2"})

    def test_reverse_metric_direction_has_no_conflict(self):
        rules = [("gate", "H", "air", "min", "le", 900),
                 ("gate", "H", "road", "min", "gt", 900)]
        self.assertEqual(find_conflicts(rules), set())

    def test_subset_maximum_cannot_exceed_set_maximum(self):
        rules = [("gate", "H", "road", "max", "le", 1200),
                 ("gate", "P", "road", "max", "gt", 1200)]
        self.assertEqual(find_conflicts(rules), {"R1", "R2"})

    def test_distinct_facilities_can_satisfy_opposite_existentials(self):
        rules = [("gate", "H", "road", "min", "le", 1000),
                 ("gate", "H", "road", "max", "gt", 1000)]
        self.assertEqual(find_conflicts(rules), set())

    def test_composition_tracks_boundary_to_road_transitively(self):
        rules = [("boundary", "H", "air", "min", "gt", 1000),
                 ("gate", "H", "road", "min", "le", 1000)]
        self.assertEqual(find_conflicts(rules), {"R1", "R2"})


if __name__ == "__main__":
    unittest.main()
