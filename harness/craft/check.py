"""Independent consumer of the Craft evidence record, run from the repository root."""
import json
from pathlib import Path
import re
import sys

from harness.craft.provider import scenarios
from tools.sensor import FIXTURE, replay


def verify(record):
    if (not re.fullmatch("ev_[0-9a-f]{64}", record["id"])
            or record["environment"]["engine"] != "plugin:cdr_sensor"
            or record["operation"] != "cdr_sensor_observe"
            or record["result"].get("isError", False)):
        raise ValueError("wrong evidence envelope")
    data = record["result"]["structuredContent"]
    observed, cases = data["observations"], scenarios()
    if (data["sensor"] != "synthetic.level.v1" or data["qemu"] != "10.0.13"
            or observed.keys() != cases.keys()):
        raise ValueError("unexpected provider or scenario set")
    counts = {}
    for name, commands in cases.items():
        row = observed[name]
        expected = "".join(replay(commands))
        if name == "baseline" and expected != (FIXTURE / "expected.txt").read_text().strip():
            raise ValueError("baseline changed")
        if (row["commands"] != commands or not re.fullmatch("[0-9a-f]{64}", row["image_sha256"])
                or row["traces"] != {"kvm": expected, "tcg": expected}):
            raise ValueError(f"unresolved trace: {name}")
        counts[name] = len(commands)
    return counts


if __name__ == "__main__":
    receipt = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps({"checks_per_accelerator": verify(receipt), "evidence": receipt["id"]}))
