# BLE Census Harness

`census.py` performs the minimum non-mutating census needed by Connected Device Recovery:

1. scan BLE advertisements;
2. optionally select one exact device;
3. connect without pairing;
4. enumerate services and characteristic metadata;
5. disconnect;
6. emit normalized JSONL trace events.

It contains **no characteristic read/write, notification subscription, pairing, actuator, or firmware path**.

## Install

```sh
python -m pip install "bleak>=3.0,<4"
```

## Scan only

```sh
python harness/ble/census.py \
  --scan-seconds 8 \
  --specimen specimen-001 \
  --experiment EXP-JH-001 \
  --output census.jsonl
```

Review the advertisement trace and then rerun with exactly one target selector.

## Enumerate an exact target

```sh
python harness/ble/census.py \
  --target-name J-MowgliII \
  --specimen specimen-002 \
  --experiment EXP-JH-002 \
  --output mowgli-census.jsonl
```

Use `--target-address` instead when multiple devices advertise the same name. On macOS the identifier shown by CoreBluetooth is platform-specific rather than a hardware MAC address.

`--passive` requests passive scanning where Bleak supports it; macOS/CoreBluetooth does not support passive mode. Active advertisement scanning may therefore be required there, but the harness still performs no GATT reads or writes.

The output shape follows `schemas/trace.schema.json`.

## Virtual peripheral lifecycle

From the repository root with Python 3.10+ and jsonschema 4 installed, run

```sh
python -m harness.ble.virtual
python -m harness.ble.virtual --json
python -m harness.ble.virtual --trace fresh-after-loss
```

These commands run offline. The fixture has a fixed fictional identity and
one read-only level descriptor. It uses the census event serializers without
importing a radio backend. No data is read from or sent to a device.

The table reports whether each case met its own expectation. COMPLETE means
that a single virtual session supplied the expected metadata and closed
normally. A loss, incomplete inventory, ambiguous label or descriptor change
must not return a usable candidate. Reconnection starts with a new advertisement
and must collect the inventory again. The test compares the last session
against the baseline in order, preserving changed properties. Empty traces
stay MISSING. A successful negative test is not a successful connection.

For automation and agents require exit 0, schema virtual-peripheral/v1,
scope synthetic and pass true. The trace option emits JSONL for one case and
does not determine a verdict. The resolver accepts only an exact unique label
in a caller-supplied catalog. It never authenticates identity or infers support
from a prefix. A match is a catalog candidate only.
