import unittest

from representations import compile_contract, compile_patterns


class RepresentationTests(unittest.TestCase):
    def test_normalized_contracts_match(self):
        operations = {
            "flood_clearance": {"origin": "boundary", "destination": "flood_polygon", "metric": "euclidean_m", "threshold_m": 500},
            "road_access": {"origin": "centroid", "destination": "road_line", "metric": "euclidean_m", "threshold_m": 300},
        }
        links = {"clearance": "flood_clearance", "access": "road_access"}
        contract = {"rules": operations, "filter_inputs": links, "exclude_intersecting_parcels": True, "affected": []}
        instances = {
            key: {"pattern": pattern, "parameters": parameters}
            for (key, parameters), pattern in zip(operations.items(), ("MinSeparation", "MaxAccessDistance"))
        }
        submission = {"instances": instances, "filter_inputs": links, "exclude_intersecting_parcels": True, "affected": []}
        self.assertEqual(compile_patterns(submission), compile_contract(contract))

    def test_pattern_composition_rejects_swapped_inputs(self):
        parameters = {"origin": "centroid", "destination": "flood_polygon", "metric": "euclidean_m", "threshold_m": 500}
        submission = {
            "instances": {
                "flood_clearance": {"pattern": "MinSeparation", "parameters": parameters},
                "road_access": {"pattern": "MaxAccessDistance", "parameters": dict(parameters, destination="road_line")},
            },
            "filter_inputs": {"clearance": "road_access", "access": "flood_clearance"},
            "exclude_intersecting_parcels": True,
            "affected": [],
        }
        with self.assertRaisesRegex(ValueError, "port"):
            compile_patterns(submission)
