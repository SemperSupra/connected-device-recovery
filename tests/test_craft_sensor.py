"""Offline contract checks. Actual QEMU boots are isolated in the guest job."""
import copy
import unittest
from unittest.mock import patch

from harness.craft.check import verify
from harness.craft.provider import respond, scenarios
from tools.sensor import replay


def envelope():
    rows = {}
    for case, commands in scenarios().items():
        trace = "".join(replay(commands))
        rows[case] = {"commands": commands, "image_sha256": "a" * 64,
                      "traces": {"kvm": trace, "tcg": trace}}
    data = {"sensor": "synthetic.level.v1", "qemu": "10.0.13", "observations": rows}
    return {"operation": "cdr_sensor_observe", "environment": {"engine": "plugin:cdr_sensor"},
            "id": "ev_" + "b" * 64, "result": {"structuredContent": data}}


class CraftContracts(unittest.TestCase):
    def test_discovery_cannot_start_a_guest(self):
        with patch("harness.craft.provider.observe") as run:
            listing = respond({"id": 1, "method": "tools/list"})["result"]["tools"]
            self.assertEqual([tool["name"] for tool in listing], ["observe"])
            self.assertFalse(listing[0]["inputSchema"]["additionalProperties"])
            for name, args in (("other", {}), ("observe", {"image": "unapproved"}),
                               ("observe", {"commands": "R"}), ("observe", None)):
                msg = {"id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}}
                self.assertIn("error", respond(msg))
            self.assertIsNone(respond({"method": "tools/call", "params": {"name": "observe"}}))
            run.assert_not_called()

    def test_failure_is_explicit_and_sanitized(self):
        with patch("harness.craft.provider.observe", side_effect=OSError("sentinel")):
            result = respond({"id": 9, "method": "tools/call", "params": {"name": "observe"}})
            self.assertTrue(result["result"]["isError"])
            self.assertNotIn("sentinel", str(result))

    def test_normalized_trace_contract(self):
        from tools.compare_sensor_evidence import assess
        summary = assess(envelope())
        self.assertEqual(len(summary["matched"]), 6)
        self.assertEqual(sum(summary["matched"].values()), 486)

    def test_transition_coverage_and_cold_start(self):
        # Independent walk over the generated sweep, including no-op transitions.
        seen = set()
        level, online = 5, True
        for op in scenarios()["transitions"]:
            seen.add((level, online, op))
            if op in "DC":
                online = op == "C"
            elif online and op == "+" and level < 6:
                level += 1
            elif online and op == "-" and level > 4:
                level -= 1
        self.assertEqual(len(seen), 36)
        self.assertEqual("".join(replay(scenarios()["restart"])), "54____4")

    def test_missing_and_contradictory_evidence_fails(self):
        base = envelope()
        self.assertEqual(verify(base), {"baseline": 20, "transitions": 216, "restart": 7})
        for case in scenarios():
            for value in ("", "....", "5", "invalid"):
                doc = copy.deepcopy(base)
                row = doc["result"]["structuredContent"]["observations"][case]
                row["traces"]["kvm"] = value
                with self.assertRaises(ValueError):
                    verify(doc)
        for key in ("qemu", "sensor"):
            doc = copy.deepcopy(base)
            doc["result"]["structuredContent"][key] = "unknown"
            with self.assertRaises(ValueError):
                verify(doc)
        base["result"]["isError"] = True
        with self.assertRaises(ValueError):
            verify(base)
