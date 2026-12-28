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

## Direct Craft observation

The [Craft workflow](../.github/workflows/craft-sensor.yml) uses the known
public CRE CLI build after verifying the archive digest. If unavailable, it
builds the pinned source with the locked dependencies. QEMU is built from
the same pinned release as the standalone guest workflow.

The disposable runner registers a single zero-input MCP tool, observe.
It accepts no paths, commands or targets. The workflow verifies a clean-room
refusal before invoking the provider with explicit run consent on the
synthetic guest. The provider does not read the expected trace. It emits
the boot image digest, commands and observed output for each fresh boot.
No external devices or accounts are involved.

The three cases exercise the 20-command baseline, a 216-command sweep over
all 36 combinations of level, connectivity and operation, and seven steps
after cold start. Each runs under both KVM and TCG. The restart case leaves
the device disconnected through an attempted read, then reconnects at the
previous level. The guest boots anew between cases.

For offline review, save the JSON portion of the CDR_RECEIPT log line as
sensor-evidence.json. From the repository root with jsonschema installed run

```sh
python -m harness.craft.check sensor-evidence.json
python -m tools.compare_sensor_evidence sensor-evidence.json
```

The first command compares the actual trace against the reference model.
The second validates normalized CDR observations and checks ordered equality
with the [trace comparator](../harness/diff/README.md). Synthetic timestamps
encode position. Missing, contradictory or incomplete inputs fail the check.
These tools verify consistency. Verify the originating workflow run, commit
and provider separately before accepting evidence. A simulated sensor cannot
establish hardware fidelity or qualify a commercial device.
