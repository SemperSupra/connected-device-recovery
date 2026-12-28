import json
import unittest
from unittest.mock import patch

from harness.ble.virtual import CASES, CATALOG, LABEL, emit, evaluate, resolve_profile, run


class VirtualTests(unittest.TestCase):
    def test_scenarios(self):
        with patch.dict("sys.modules", {"bleak": None}):
            report = run()
            self.assertTrue(report["pass"])
            self.assertFalse(report["physical_qualification"])
            self.assertEqual(len(report["cases"]), 14)
            self.assertEqual(report, run())

    def test_every_truncation_loses_candidate(self):
        events = list(emit(CASES["baseline"]))
        for cut in range(len(events)):
            self.assertIsNone(evaluate(events[:cut])[1])
        for gap in range(len(events)):
            self.assertIsNone(evaluate(events[:gap] + events[gap + 1:])[1])

    def test_no_write_or_read_events(self):
        for case in CASES.values():
            for event in emit(case):
                self.assertIn(event["kind"], ("advertisement", "marker", "gatt-service", "gatt-characteristic"))
                self.assertIsNone(event["value_hex"])
                self.assertTrue(event["provenance"]["synthetic"])

    def test_wrong_identity_and_mixed_scope_fail(self):
        for field in ("experiment", "specimen", "device_identity", "source", "value_hex"):
            events = list(emit(CASES["baseline"]))
            events[2][field] = "different"
            self.assertIsNone(evaluate(events)[1])
        events = list(emit(CASES["baseline"]))
        events[-1]["provenance"]["synthetic"] = False
        self.assertEqual(evaluate(events), ("OUT_OF_SCOPE", None))

    def test_exact_identity(self):
        for name in (LABEL.lower(), LABEL + " ", LABEL[:-1]):
            self.assertEqual(resolve_profile(CATALOG, name), ("UNKNOWN", None))
        self.assertEqual(resolve_profile(CATALOG * 2, LABEL), ("AMBIGUOUS", None))

    def test_trace_is_reproducible(self):
        case = CASES["fresh-after-loss"]
        self.assertEqual(json.dumps(list(emit(case))), json.dumps(list(emit(case))))
        self.assertEqual(evaluate(list(emit(case))), ("COMPLETE", "L2"))
