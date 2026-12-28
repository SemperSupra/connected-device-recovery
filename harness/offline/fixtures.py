"""Fictional 3x2 thermal frame and room observation fixtures. No device I/O."""
import argparse
import json
import struct
from dataclasses import dataclass, field

# Two padded rows, in tenths of a degree with a synthetic zero point of 1000.
LITTLE = bytes.fromhex("e8 03 d4 03 ff ff aa 55  36 05 e9 03 4c 04 55 aa")
BIG = bytes.fromhex("03 e8 03 d4 ff ff aa 55  05 36 03 e9 04 4c 55 aa")
REFERENCE = ((0, -20, None), (334, 1, 100))


def decode(frame, *, order, stride=8):
    if order not in ("little", "big") or type(stride) is not int or not 6 <= stride <= 64:
        raise ValueError("invalid layout")
    if len(frame) != 2 * stride:
        raise ValueError("unexpected frame length")
    row = struct.Struct("<3H" if order == "little" else ">3H")
    return tuple(tuple(None if x == 65535 else x - 1000 for x in row.unpack_from(frame, offset))
                 for offset in (0, stride))


def compare_grid(actual):
    if actual is None:
        return "MISSING"
    if len(actual) != 2 or any(len(row) != 3 for row in actual):
        return "CONTRADICTED"
    missing = False
    for reference_row, actual_row in zip(REFERENCE, actual):
        for expected, sample in zip(reference_row, actual_row):
            if sample is None and expected is not None:
                missing = True
            elif type(sample) is not type(expected) or sample != expected:
                return "CONTRADICTED"
    return "MISSING" if missing else "MATCH"


@dataclass
class Room:
    """One read-only state mirror per synthetic room."""
    epoch: int = -1
    sequence: int = -1
    values: dict = field(default_factory=dict)
    state: str = "MISSING"
    last: tuple | None = None

    def observe(self, epoch, seq, kind, data):
        if any(type(n) is not int or n < 0 for n in (epoch, seq)):
            raise ValueError("invalid position")
        if kind not in ("snapshot", "change", "lost") or type(data) is not dict:
            raise ValueError("invalid event")
        if (kind == "snapshot" and data.keys() != {"light", "level"}
                or kind == "change" and not data
                or kind == "lost" and data
                or set(data) - {"light", "level"}
                or "light" in data and type(data["light"]) is not bool
                or "level" in data and (type(data["level"]) is not int or not 0 <= data["level"] <= 100)):
            raise ValueError("invalid fields")
        if (epoch, seq) < (self.epoch, self.sequence):
            return "STALE"
        if (epoch, seq) == (self.epoch, self.sequence):
            if self.last == (kind, data):
                return "DUPLICATE"
            self.values.clear()
            self.state = "CONTRADICTED"
            return self.state
        contiguous = epoch == self.epoch and seq == self.sequence + 1 and self.state == "CURRENT"
        self.epoch, self.sequence = epoch, seq
        self.last = (kind, data.copy())
        if kind == "snapshot":
            self.values = data.copy()
            self.state = "CURRENT"
        elif kind == "change" and contiguous:
            self.values.update(data)
        else:
            self.values.clear()
            self.state = "MISSING"
        return self.state


def cases():
    yield "grid/little", compare_grid(decode(LITTLE, order="little")), "MATCH"
    yield "grid/big", compare_grid(decode(BIG, order="big")), "MATCH"
    yield "grid/byte-order", compare_grid(decode(BIG, order="little")), "CONTRADICTED"
    yield "grid/missing", compare_grid(None), "MISSING"
    yield "grid/mirror", compare_grid(tuple(row[::-1] for row in REFERENCE)), "CONTRADICTED"
    yield "grid/dropped-pixel", compare_grid(((0, None, None), REFERENCE[1])), "MISSING"
    for label, frame in (("short", LITTLE[:-1]), ("trailing", LITTLE + b"x")):
        try:
            decode(frame, order="little")
        except ValueError:
            yield "grid/" + label, "REJECTED", "REJECTED"
        else:
            yield "grid/" + label, "ACCEPTED", "REJECTED"
    room = Room()
    start = {"level": 12, "light": False}
    changed = {"level": 23, "light": False}
    for label, event, expected, visible in [
        ("start", (0, 0, "snapshot", start), "CURRENT", start),
        ("update", (0, 1, "change", {"level": 23}), "CURRENT", changed),
        ("duplicate", (0, 1, "change", {"level": 23}), "DUPLICATE", changed),
        ("conflict", (0, 1, "change", {"level": 99}), "CONTRADICTED", {}),
        ("conflict-replay", (0, 1, "change", {"level": 23}), "DUPLICATE", {}),
        ("repair", (0, 3, "snapshot", start), "CURRENT", start),
        ("gap", (0, 5, "change", {"light": True}), "MISSING", {}),
        ("late", (0, 4, "change", {"level": 0}), "STALE", {}),
        ("refresh", (0, 6, "snapshot", changed), "CURRENT", changed),
        ("disconnect", (0, 7, "lost", {}), "MISSING", {}),
        ("new-epoch", (1, 0, "change", {"light": True}), "MISSING", {}),
        ("old-snapshot", (0, 8, "snapshot", start), "STALE", {}),
        ("restored", (1, 1, "snapshot", start), "CURRENT", start),
    ]:
        result = room.observe(*event)
        yield "room/" + label, result if room.values == visible else "WRONG_STATE", expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = [{"case": name, "observed": got, "expected": expected, "pass": got == expected}
            for name, got, expected in cases()]
    passed = all(row["pass"] for row in rows)
    if args.json:
        print(json.dumps({"schema": "offline-fixtures/v1", "scope": "synthetic",
                          "execution_authority": "NONE", "pass": passed, "cases": rows}, sort_keys=True))
    else:
        for row in rows:
            print(f"{row['case']:24} {row['observed']:16} {'PASS' if row['pass'] else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
