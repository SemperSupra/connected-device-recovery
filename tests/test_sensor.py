import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import jsonschema
import yaml

from tools.sensor import compare, replay, provider
from tools.validate_campaign_state import validate_documents


class Contracts(unittest.TestCase):
    def validate(self, status, deps, allowed="PASS"):
        root = Path("fixtures/campaign-contract")
        work = yaml.safe_load(next((root / "worksets").glob("*.yaml")).read_text())
        work["work"][0].update(status=status, blocked_by=deps)
        work["policy"]["continue_on"] = allowed
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "sample.yaml").write_text(yaml.safe_dump(work))
            return str(validate_documents(root / "campaigns", path,
                       Path("schemas/campaign.schema.json"), Path("schemas/workset.schema.json")))

    def test_graph(self):
        for deps in (["F1"], ["F2"]):
            self.assertIn("dependency cycle", self.validate("PASS", deps))
        self.assertIn("unknown item", self.validate("PASS", ["F3"]))
        self.assertIn("requires F1", self.validate("PARTIAL", []))
        self.assertEqual(self.validate("DONE", [], ["DONE", "PASS"]), "[]")


class Sensor(unittest.TestCase):
    schema = json.loads(Path("schemas/sensor-receipt.schema.json").read_text())

    def cli(self, *args, code=0):
        proc = subprocess.run([sys.executable, "tools/sensor.py", *args],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc.stdout

    def test_audiences(self):
        self.assertIn("Synthetic trace matched", self.cli("replay"))
        contract = json.loads(self.cli("describe", "--json"))
        first = self.cli("replay", "--json")
        self.assertEqual(first, self.cli("replay", "--json"))
        receipt = json.loads(first)
        self.assertEqual(receipt["capability"], contract["id"])
        self.assertEqual(len(receipt["events"]), 20)
        jsonschema.validate(receipt, self.schema)

    def test_unresolved(self):
        result = compare("RRR", "555", ".4", "file")
        self.assertEqual([e["state"] for e in result["events"]],
                         ["MISSING", "CONTRADICTED", "MISSING"])
        jsonschema.validate(result, self.schema)
        result["matched"] = True
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(result, self.schema)

    def test_supersession_and_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "trace"
            trace.write_text(".4")
            first = json.loads(self.cli("compare", str(trace), "--json", code=1))
            current = json.loads(self.cli("compare", "harness/sensor/expected.txt", "--json"))
            trace.write_text(json.dumps([first, current]))
            chain = json.loads(self.cli("history", str(trace), "--json"))["history"]
            self.assertEqual([e["state"] for e in chain], ["SUPERSEDED", "CURRENT"])
            self.assertFalse(chain[0]["matched"])
            trace.write_text(json.dumps([current, first]))
            self.cli("history", str(trace), code=1)
            first["matched"] = True
            trace.write_text(json.dumps([first, current]))
            self.cli("history", str(trace), code=2)

    def test_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "trace"
            trace.write_text(".4")
            self.cli("compare", str(trace), "--json", code=1)
            trace.write_text("invalid")
            self.cli("compare", str(trace), code=2)
            self.cli("provider", str(trace), code=2)
        with self.assertRaises(ValueError):
            list(replay("!"))

    def test_model(self):
        self.assertEqual("".join(replay("D+-RC--+++")), "____544566")
        self.assertEqual("".join(replay("R")), "5")

    def test_provider(self):
        parts = {j: dict(job=j, run_id="1", verdict="pass")
                 for j in ("plugin-gate", "craft-build", "qemu-pinned")}
        parts["plugin-gate"].update(evidence_engine="plugin:qemu_cre", evidence_id="ev_test",
                                    steps={"clean_room_refusal_without_deep": "pass"})
        parts["craft-build"]["upstream_commit"] = "1ef349279e543643774c152f500fd3d8a205f2ba"
        parts["qemu-pinned"].update(qemu_pin="10.0.13", marker_found=True,
                                    accel="tcg", accel_is_hardware=False)
        doc = dict(workflow="craft-cre-rdte", run_id="1", details=parts,
                   job_results=dict.fromkeys(parts, "success"))
        self.assertEqual(provider(doc)["sensor_result"], "UNKNOWN")
        for field, value in (("run_id", "2"), ("accel_is_hardware", True),
                             ("marker_found", False), ("verdict", "fail")):
            guest = parts["qemu-pinned"]
            old = guest[field]
            guest[field] = value
            with self.assertRaises(ValueError):
                provider(doc)
            guest[field] = old
