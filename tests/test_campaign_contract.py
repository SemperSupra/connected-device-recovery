from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import yaml

from tools.validate_campaign_state import validate_documents


class CampaignContractTest(unittest.TestCase):
    def test_frontier_contract(self):
        result = subprocess.run(
            [sys.executable, "tools/validate_campaign_state.py", "--frontier", "json",
             "--campaign-root", "fixtures/campaign-contract/campaigns",
             "--workset-root", "fixtures/campaign-contract/worksets"],
            capture_output=True, text=True, check=True)
        report = json.loads(result.stdout)
        self.assertEqual(report["execution_authority"], "NONE")
        self.assertEqual([row["item"] for row in report["frontier"]], ["F2"])
        self.assertEqual(report["statuses"], {"PASS": 1, "READY_NONLOCAL": 1})

    def test_pending_gate_and_invalid_data(self):
        root = pathlib.Path("fixtures/campaign-contract")
        work = yaml.safe_load(next((root / "worksets").glob("*.yaml")).read_text())
        report = {}
        with tempfile.TemporaryDirectory() as folder:
            out = pathlib.Path(folder)
            def run():
                (out / "a.yaml").write_text(yaml.safe_dump(work))
                return validate_documents(root / "campaigns", out, pathlib.Path("schemas/campaign.schema.json"),
                                          pathlib.Path("schemas/workset.schema.json"), report=report)
            work["work"][0]["status"] = "PARTIAL"
            work["work"][1]["status"] = "BLOCKED"
            self.assertFalse(run())
            self.assertEqual([row["item"] for row in report["frontier"]], ["F1"])
            work["work"][0]["status"] = "PASS"
            self.assertFalse(run())
            self.assertEqual(report["frontier"][0]["status"], "BLOCKED")
            (out / "b.yaml").write_text(yaml.safe_dump(work))
            self.assertIn("duplicate workset identity", str(run()))
            self.assertEqual(report, {})

    def test_valid_fixture(self):
        cp = subprocess.run(
            [
                sys.executable,
                "tools/validate_campaign_state.py",
                "--campaign-root", "fixtures/campaign-contract/campaigns",
                "--workset-root", "fixtures/campaign-contract/worksets",
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertIn("campaign-state-validation=PASS", cp.stdout)


if __name__ == "__main__":
    unittest.main()
