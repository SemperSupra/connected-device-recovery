"""Offline synthetic level sensor and evidence comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "harness" / "sensor"
ACTIONS = {"R": "read", "+": "raise", "-": "lower", "C": "connect",
           "D": "disconnect", "X": "invalid command"}
CAPABILITY = {
    "id": "synthetic.level.v1", "scope": "offline synthetic only",
    "commands": ACTIONS, "levels": [4, 5, 6], "initial": 5,
    "symbols": {"_": "offline", "?": "invalid command"},
    "operations": {"describe": "show contract", "replay": "run Python model",
                   "compare": "check one trace file", "history": "verify ordered receipt array", "provider": "read CRE summary"},
    "exit": {"0": "match or description", "1": "unresolved", "2": "bad input"},
    "receipt_schema": "schemas/sensor-receipt.schema.json",
}


def replay(commands):
    level, online = 5, True
    for op in commands:
        if op not in ACTIONS:
            raise ValueError("unrecognized fixture opcode")
        if op == "X":
            yield "?"
            continue
        if op in "CD":
            online = op == "C"
        if online:
            level = min(6, max(4, level + {"+": 1, "-": -1}.get(op, 0)))
        yield str(level) if online else "_"


def compare(commands, expected, actual, source):
    if not commands or len(commands) != len(expected):
        raise ValueError("fixture length mismatch")
    if set(commands) - ACTIONS.keys() or set(expected) - set("456_?"):
        raise ValueError("invalid fixture")
    if len(actual) > len(expected) or set(actual) - set("456_?."):
        raise ValueError("invalid trace")
    events = []
    for index, (op, want) in enumerate(zip(commands, expected)):
        got = actual[index:index + 1]
        state = ("MISSING" if not got or got == "." else
                 "MATCH" if got == want else "CONTRADICTED")
        events.append(dict(index=index, command=op, expected=want,
                           observed=None if state == "MISSING" else got, state=state))
    digest = hashlib.sha256((commands + "\n" + expected).encode()).hexdigest()
    return dict(capability=CAPABILITY["id"], source=source, fixture_sha256=digest,
                events=events, matched=all(e["state"] == "MATCH" for e in events))


def provider(summary):
    # Consumer compatibility only. Provider success cannot validate a sensor.
    parts = summary["details"]
    build, gate, guest = (parts[name] for name in ("craft-build", "plugin-gate", "qemu-pinned"))
    run = summary["run_id"]
    if not isinstance(run, str) or not run.isdecimal() or summary["workflow"] != "craft-cre-rdte":
        raise ValueError("unexpected provider identity")
    for job in ("craft-build", "plugin-gate", "qemu-pinned"):
        item = parts[job]
        if (item["run_id"] != run or item["job"] != job or item["verdict"] != "pass"
                or summary["job_results"][job] != "success"):
            raise ValueError("inconsistent provider receipt")
    if not (build["upstream_commit"] == "1ef349279e543643774c152f500fd3d8a205f2ba"
            and gate["evidence_engine"] == "plugin:qemu_cre"
            and gate["evidence_id"].startswith("ev_")
            and gate["steps"]["clean_room_refusal_without_deep"] == "pass"
            and guest["qemu_pin"] == "10.0.13" and guest["marker_found"] is True
            and guest["accel"] in ("kvm", "tcg")
            and guest["accel_is_hardware"] is (guest["accel"] == "kvm")):
        raise ValueError("provider contract mismatch")
    return dict(scope="provider report only", run=run, evidence=gate["evidence_id"],
                accel=guest["accel"], sensor_result="UNKNOWN")


def history(records, commands, expected):
    """Check one explicitly ordered series without modifying its source receipts."""
    if not isinstance(records, list) or not records:
        raise ValueError("supply a nonempty array of receipts from one source")
    chain = []
    for record in records:
        source = record["source"]
        if source not in ("file", "python") or source != records[0]["source"]:
            raise ValueError("mixed or unknown sources")
        actual = "".join("." if e["observed"] is None else e["observed"]
                         for e in record["events"])
        if source == "python" and actual != "".join(replay(commands)):
            raise ValueError("Python receipt does not replay")
        canonical = json.dumps(record, sort_keys=True)
        if canonical != json.dumps(compare(commands, expected, actual, source), sort_keys=True):
            raise ValueError("receipt does not match fixture and observations")
        chain.append({"sha256": hashlib.sha256(canonical.encode()).hexdigest(),
                      "state": "SUPERSEDED", "matched": record["matched"]})
    chain[-1]["state"] = "CURRENT"
    return {"history": chain, "matched": records[-1]["matched"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=CAPABILITY["operations"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if bool(args.path) != (args.operation in ("provider", "compare", "history")):
            raise ValueError("compare, history and provider require a file")
        if args.operation == "describe":
            result = CAPABILITY
        elif args.operation == "provider":
            result = provider(json.loads(args.path.read_text(encoding="utf-8")))
        else:
            commands, expected = [(FIXTURE / name).read_text(encoding="ascii").rstrip("\n")
                                  for name in ("commands.txt", "expected.txt")]
            if args.operation == "history":
                result = history(json.loads(args.path.read_text(encoding="utf-8")), commands, expected)
            else:
                actual = (args.path.read_text(encoding="ascii").removesuffix("\n")
                          if args.path else "".join(replay(commands)))
                result = compare(commands, expected, actual, "file" if args.path else "python")
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    if args.json or "events" not in result:
        print(json.dumps(result, indent=None if args.json else 2, sort_keys=True))
    else:
        for event in result["events"]:
            print(f"{event['index']:2} {ACTIONS[event['command']]:16} "
                  f"expected {event['expected']} got {event['observed'] or '.'} {event['state']}")
        print("Synthetic trace matched" if result["matched"] else "Check unresolved observations")
    return 0 if result.get("matched", True) else 1


if __name__ == "__main__":
    sys.exit(main())
