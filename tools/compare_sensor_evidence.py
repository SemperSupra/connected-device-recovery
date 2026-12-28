"""Check owned Craft observations using the normalized CDR trace comparator."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

from harness.craft.check import verify
from harness.diff.compare import compare, validate_events
from tools.sensor import ROOT, replay


def events(case, commands, trace, origin):
    # Synthetic timestamps are fixture positions, never guest wall-clock claims.
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    return [{"ts": (start + timedelta(seconds=index)).isoformat(),
             "source": "instrumentation", "kind": "observation",
             "experiment": case, "specimen": "synthetic.level.v1",
             "semantic": {"ordinal": index, "command": commands[index], "display": value},
             "provenance": {"origin": origin, "clock": "synthetic"}}
            for index, value in enumerate(trace)]


def assess(receipt):
    counts = verify(receipt)
    schema = json.loads((ROOT / "schemas/trace.schema.json").read_text())
    rows = receipt["result"]["structuredContent"]["observations"]
    summary = {}
    for case, row in rows.items():
        commands = row["commands"]
        expected = events(case, commands, replay(commands), "python")
        validate_events(expected, schema, source="model")
        for mode, trace in row["traces"].items():
            actual = events(case, commands, trace, mode)
            validate_events(actual, schema, source=mode)
            diff = compare(expected, actual, kinds={"observation"})
            if not diff["equal"] or diff["equal_event_count"] != counts[case]:
                raise ValueError(f"{case} {mode} mismatch")
            summary[f"{case}/{mode}"] = diff["equal_event_count"]
    return {"evidence": receipt["id"], "matched": summary, "scope": "synthetic only"}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m tools.compare_sensor_evidence sensor-evidence.json")
    print(json.dumps(assess(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), sort_keys=True))
