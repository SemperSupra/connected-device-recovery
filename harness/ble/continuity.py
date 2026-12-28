"""Offline profile continuity experiment. No radio, devices or user input."""
import argparse
from dataclasses import dataclass, replace
from itertools import product
import json

from harness.ble.virtual import resolve_profile


@dataclass(frozen=True)
class Profile:
    label: str
    key: str
    # Complete, canonical control definition supplied by the caller.
    definition: tuple[tuple[str, str], ...]

    def valid(self):
        return (all(type(s) is str and s.strip() for s in (self.label, self.key))
                and type(self.definition) is tuple and bool(self.definition)
                and all(type(pair) is tuple and len(pair) == 2 and
                        all(type(s) is str and s.strip() for s in pair)
                        for pair in self.definition)
                and len(dict(self.definition)) == len(self.definition)
                and self.definition == tuple(sorted(self.definition)))


def retain(previous, catalog, same_session):
    """Return a still valid selection or None. Never select or re-arm automatically."""
    if same_session is not True or not isinstance(previous, Profile) or not previous.valid():
        return None
    rows = tuple(catalog)
    if not all(isinstance(row, Profile) and row.valid() for row in rows):
        return None
    state, key = resolve_profile([(r.label, r.key) for r in rows], previous.label)
    if state != "CANDIDATE" or key != previous.key:
        return None
    matches = [r for r in rows if r.key == key]
    return previous if matches == [previous] else None


BASE = Profile("Synthetic Lamp", "L1", (("mode", "white"), ("range", "10")))
FACTORS = ("duplicate_label", "replacement_key", "duplicate_key", "mode_change",
           "range_change", "new_session")


def scenario(bits):
    duplicate, changed, alias, mode, limit, new = bits
    row = Profile(BASE.label, "L2" if changed else BASE.key,
                  (("mode", "amber" if mode else "white"), ("range", "5" if limit else "10")))
    rows = [row]
    if duplicate:
        rows.append(row)
    if alias:
        rows.append(replace(row, label="Alternate Lamp"))
    return rows, not new


def experiment():
    stale, errors, kept = [], [], 0
    for bits in product((False, True), repeat=len(FACTORS)):
        rows, same = scenario(bits)
        expected = not any(bits)
        state, key = resolve_profile([(x.label, x.key) for x in rows], BASE.label)
        if state == "CANDIDATE" and key == BASE.key and not expected:
            stale.append(bits)
        result = retain(BASE, rows, same)
        kept += result is not None
        if ((result is not None) != expected or retain(result, rows, same) != result
                or retain(result, [BASE], True) != result):
            errors.append(bits)
    return {"scope": "synthetic-only", "factors": FACTORS, "cases": 2 ** len(FACTORS),
            "identity_only_false_retains": len(stale), "retained": kept,
            "mismatches": errors, "physical_qualification": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = experiment()
    print(json.dumps(result, sort_keys=True) if args.json else
          f"{result['cases']} synthetic cases, {result['retained']} retained, "
          f"{len(result['mismatches'])} mismatches")
    if result["mismatches"] or result["retained"] != 1 or result["identity_only_false_retains"] != 15:
        raise SystemExit(1)
