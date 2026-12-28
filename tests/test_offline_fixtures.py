import unittest

from harness.offline.fixtures import BIG, LITTLE, REFERENCE, Room, cases, compare_grid, decode


class Fixtures(unittest.TestCase):
    def test_receipt(self):
        rows = list(cases())
        self.assertEqual(len(set(n for n, _, _ in rows)), 21)
        self.assertEqual(rows, list(cases()))
        for name, observed, expected in rows:
            self.assertEqual(observed, expected, name)

    def test_layout(self):
        for frame, order in ((LITTLE, "little"), (BIG, "big")):
            for stride in range(6, 65):
                packed = b"".join(frame[i:i+6] + b"!" * (stride - 6) for i in (0, 8))
                self.assertEqual(decode(packed, order=order, stride=stride), REFERENCE)
        for size in range(len(LITTLE)):
            with self.assertRaises(ValueError):
                decode(LITTLE[:size], order="little")

    def test_grid_disagreement_precedes_missing(self):
        self.assertEqual(compare_grid(((None, 42, None), REFERENCE[1])), "CONTRADICTED")
        self.assertEqual(compare_grid(((False, -20, None), REFERENCE[1])), "CONTRADICTED")

    def test_stale_and_gap_do_not_revive_state(self):
        room = Room()
        for epoch in range(64):
            base = {"light": False, "level": epoch}
            room.observe(epoch, 0, "snapshot", base)
            base["level"] = 0
            self.assertEqual(room.values["level"], epoch)
            room.observe(epoch, 2, "change", {"level": 10})
            for i in (1, 3, 4):
                room.observe(epoch, i, "change", {"level": 4})
                self.assertFalse(room.values)

    def test_invalid_update_is_atomic(self):
        room = Room()
        room.observe(0, 0, "snapshot", {"light": True, "level": 0})
        for payload in ({"level": 101}, {"level": True}, {"light": 0}, {"unknown": 2}, {}):
            with self.assertRaises(ValueError):
                room.observe(0, 1, "change", payload)
            self.assertEqual(room.sequence, 0)
            self.assertEqual(room.values, {"light": True, "level": 0})
