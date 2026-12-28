import unittest
from dataclasses import replace
from harness.ble.continuity import BASE, experiment, retain


class ContinuityTests(unittest.TestCase):
    def test_matrix(self):
        result = experiment()
        self.assertEqual((result["cases"], result["retained"], result["mismatches"]), (64, 1, []))
        self.assertEqual(result["identity_only_false_retains"], 15)

    def test_missing_ambiguous_malformed_or_changed(self):
        for rows in ([], [BASE, BASE], [replace(BASE, label=BASE.label.lower())],
                     [replace(BASE, definition=())], [replace(BASE, key="")],
                     [replace(BASE, definition=(("mode", "white"), ("mode", "white")))],
                     [replace(BASE, definition=BASE.definition[::-1])],
                     [BASE, replace(BASE, label="Alias")], [BASE, None]):
            self.assertIsNone(retain(BASE, rows, True))

    def test_reorder_independent(self):
        other = replace(BASE, key="B", label="Other")
        for rows in ([BASE, other], [other, BASE]):
            self.assertEqual(retain(BASE, rows, True), BASE)

    def test_no_automatic_recovery(self):
        for session in (False, None, 1, "true"):
            cleared = retain(BASE, [BASE], session)
            self.assertIsNone(cleared)
            self.assertIsNone(retain(cleared, [BASE], True))

    def test_deterministic(self):
        self.assertEqual(experiment(), experiment())
