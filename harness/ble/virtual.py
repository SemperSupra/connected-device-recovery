"""Offline peripheral lifecycle fixture. No radio, device or account access."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import argparse
import json
from pathlib import Path

from harness.ble.census import advertisement_event, base_event, characteristic_event, service_event
from harness.diff.compare import compare, validate_events

SERVICE = "3b04c700-81aa-4ac7-a16d-c19ed1000001"
LEVEL = "3b04c700-81aa-4ac7-a16d-c19ed1000002"
LABEL = "Synthetic Level II"
CATALOG = ((LABEL, "L2"), ("Synthetic Level", "L1"))
META = {"specimen": "simulated-01", "experiment": "synthetic-lifecycle-v1"}
TRACE_SCHEMA = Path(__file__).resolve().parents[2] / "schemas" / "trace.schema.json"


def resolve_profile(catalog, label):
    """Report exact label candidates only. A candidate is not a device identity."""
    if not isinstance(label, str) or not label.strip():
        return "MISSING", None
    matches = [key for name, key in catalog if name == label]
    if not matches:
        return "UNKNOWN", None
    if len(matches) != 1:
        return "AMBIGUOUS", None
    return "CANDIDATE", matches[0]


@dataclass(frozen=True)
class Case:
    actions: str
    expected: str
    profile: str | None = None
    label: str | None = LABEL
    duplicate: bool = False


CASES = {
    "baseline": Case("ACSVX", "COMPLETE", "L2"),
    "cold-reconnect": Case("ACSVXACSVX", "COMPLETE", "L2"),
    "lost-link": Case("ACSL", "INTERRUPTED"),
    "fresh-after-loss": Case("ACSLACSVX", "COMPLETE", "L2"),
    "stale-cache": Case("ACSVXACX", "MISSING"),
    "changed-schema": Case("ACSVXACSWX", "CONTRADICTED"),
    "missing-label": Case("A", "MISSING", label=None),
    "prefix": Case("A", "UNKNOWN", label="Synthetic Lev"),
    "near-neighbor": Case("ACSVX", "COMPLETE", "L1", label="Synthetic Level"),
    "duplicate": Case("A", "AMBIGUOUS", duplicate=True),
    "out-of-order": Case("ACVX", "INVALID_ORDER"),
    "late-event": Case("ACSLV", "INVALID_ORDER"),
    "unclosed": Case("ACSV", "INTERRUPTED"),
    "empty": Case("", "MISSING"),
}


def emit(case):
    """Serialize synthetic events using the same normalized event constructors as the census."""
    service = SimpleNamespace(uuid=SERVICE, handle=1, description="Virtual level")
    for pos, action in enumerate(case.actions):
        if action == "A":
            event = advertisement_event(SimpleNamespace(name=None, address="virtual-01"),
                                        SimpleNamespace(local_name=case.label, service_uuids=[SERVICE]), **META)
        elif action == "S":
            event = service_event(service, identity=case.label, **META)
        elif action in "VW":
            value = SimpleNamespace(uuid=LEVEL, handle=2, description="Level",
                                    properties=["read"] if action == "V" else [])
            event = characteristic_event(service, value, identity=case.label, **META)
        else:
            marker = {"C": "connected", "L": "lost", "X": "disconnected"}[action]
            event = base_event("marker", device_identity=case.label, semantic=marker, **META)
        event["ts"] = (datetime(2000, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=pos)).isoformat()
        event["provenance"] = {"tool": "virtual-peripheral", "synthetic": True, "clock": "fixture"}
        yield event


def evaluate(events, catalog=CATALOG):
    """An incomplete or changed new session must never inherit the old profile."""
    stage, verdict, label, profile = "idle", "MISSING", None, None
    for event in events:
        if ((event.get("provenance") or {}).get("synthetic") is not True
                or any(event.get(k) != v for k, v in META.items())
                or event.get("source") != "instrumentation" or event.get("value_hex") is not None):
            return "OUT_OF_SCOPE", None
        kind, data = event["kind"], event["semantic"]
        if kind == "advertisement" and stage == "idle":
            label = data["local_name"]
            state, profile = resolve_profile(catalog, label)
            if state != "CANDIDATE":
                return state, None
            if label != event["device_identity"] or data["service_uuids"] != [SERVICE]:
                return "CONTRADICTED", None
            stage = "seen"
        elif event["device_identity"] != label:
            return "CONTRADICTED", None
        elif kind == "marker" and data == "connected" and stage == "seen":
            stage = "connected"
        elif kind == "gatt-service" and stage == "connected":
            if event["service"] != SERVICE:
                return "CONTRADICTED", None
            stage = "service"
        elif kind == "gatt-characteristic" and stage == "service":
            if (event["service"], event["characteristic"], data["properties"]) != (SERVICE, LEVEL, ["read"]):
                return "CONTRADICTED", None
            stage = "complete"
        elif kind == "marker" and data in ("disconnected", "lost") and stage in ("connected", "service", "complete"):
            verdict = "INTERRUPTED" if data == "lost" else ("COMPLETE" if stage == "complete" else "MISSING")
            if verdict != "COMPLETE":
                profile = None
            stage = "idle"
        else:
            return "INVALID_ORDER", None
    return (verdict, profile) if stage == "idle" else ("INTERRUPTED", None)


def run():
    schema = json.loads(TRACE_SCHEMA.read_text(encoding="utf-8"))
    results = {}
    for name, case in CASES.items():
        events = list(emit(case))
        validate_events(events, schema, source=name)
        catalog = CATALOG + ((LABEL, "other"),) if case.duplicate else CATALOG
        status, candidate = evaluate(events, catalog)
        results[name] = {"observed": status, "candidate": candidate, "events": len(events),
                         "pass": (status, candidate) == (case.expected, case.profile)}
    baseline = list(emit(CASES["baseline"]))
    comparisons = {}
    for key in ("cold-reconnect", "fresh-after-loss", "changed-schema", "empty"):
        other = list(emit(CASES[key]))
        start = max((i for i, ev in enumerate(other) if ev["kind"] == "advertisement"), default=0)
        comparisons[key] = compare(baseline, other[start:], kinds=None)["evidence"]
    ok = all(row["pass"] for row in results.values()) and comparisons == {
        "cold-reconnect": "MATCH", "fresh-after-loss": "MATCH",
        "changed-schema": "CONTRADICTED", "empty": "MISSING"}
    return {"schema": "virtual-peripheral/v1", "scope": "synthetic", "cases": results,
            "comparisons": comparisons, "pass": ok, "physical_qualification": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--trace", choices=CASES, help="Emit one synthetic JSONL trace")
    args = parser.parse_args()
    if args.trace:
        for event in emit(CASES[args.trace]):
            print(json.dumps(event, sort_keys=True))
        return 0
    report = run()
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        for name, row in report["cases"].items():
            print(f"{name:20} {row['observed']:16} {row['candidate'] or '-':4} "
                  f"{'PASS' if row['pass'] else 'FAIL'}")
        print("Synthetic only. No physical qualification.")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
