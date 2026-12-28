# Synthetic level sensor

This offline exercise asks whether independent implementations report the same
state after each command, including an invalid input while disconnected. It
does not qualify any commercial device. All implementations start online at
level 5. R reads, + and - saturate at 6 and 4, D disconnects and C reconnects.
Offline changes are ignored. The display is _ while offline. X always returns
? without changing state. A dot in an observed trace means missing evidence.

## Human walkthrough

Use Python 3.10 or later from the repository root. No hardware, service,
credentials or packages are needed for the CLI.

```sh
python tools/sensor.py replay
python tools/sensor.py describe --json
python tools/sensor.py compare harness/sensor/expected.txt --json
```

Replay compares the Python model with the checked-in 20-step expectation.
The third command demonstrates the interface with the expected trace as input.
Use a separately captured trace for evidence. At index 7 the invalid command
should emit ? and at index 8 reconnect should return 6.

## Automation and agents

Start with describe. Use the named operations only with local synthetic files.
Compare accepts one line of symbols. Keep position with dots for missed samples.
A truncated tail becomes MISSING. A different observed symbol is CONTRADICTED.
Exit 0 means the requested check succeeded, 1 means the trace has unresolved
events, and 2 means invalid input. Inspect stderr on 2. Capture stdout from
compare with --json even on 1. The [receipt schema](../schemas/sensor-receipt.schema.json)
checks shape. The history command recomputes labels and verdicts.

```sh
python tools/sensor.py history series.json --json
python tools/sensor.py provider rdte-summary.json --json
```

Supply history with an oldest-first JSON array from one experiment, preserving
the originals. Earlier entries become SUPERSEDED in the view while retaining
their verdicts. The last entry controls the exit status. The caller must verify
provenance and ordering. The tool cannot authenticate files or infer that two
traces came from the same device.

Provider reads the summary artifact from the public
[Craft CRE workflow](https://github.com/SemperSupra/qemu-cre/actions/runs/51978275805).
It checks selected report fields and returns the Craft evidence ID and accelerator.
The plugin used synthetic stubs. The sensor result stays UNKNOWN. Verify the
source run separately. No provider or account access is needed during replay.

## Independent runs

The [guest workflow](../.github/workflows/synthetic-sensor.yml) uses the
CRE 10.0.13 tarball digest. It compares a 16-bit guest's debug output under
KVM and TCG, then compares each trace to the same fixture. A separate job
starts an Android API 35 emulator and runs the Java implementation in two
fresh ART processes. This tests process restart, without an app UI lifecycle.
A missing accelerator or timeout fails the job. Inspect the failed step before
interpreting the trace. The [contract matrix](../.github/workflows/sensor-contracts.yml)
covers Windows, macOS and Linux. Run its tests locally with PyYAML and
jsonschema installed.

```sh
python -m unittest discover -s tests -p test_sensor.py -v
```
