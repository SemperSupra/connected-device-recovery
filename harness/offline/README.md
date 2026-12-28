# Offline observation checks

From the repository root with Python 3.10+ run

```sh
python -m harness.offline.fixtures
python -m harness.offline.fixtures --json
```

The first command prints observed outcomes. The second emits an
offline-fixtures/v1 receipt for automation or agents. Require exit 0,
synthetic scope and pass true. The expected negative outcomes are part
of the test. No input, network, device, model or account access is needed.

The thermal example uses an invented 3 by 2 image in two explicit byte
orders. Each 16-bit pixel has a zero point of 1000 and a resolution of
one tenth of a degree. A value of 65535 indicates a missing pixel.
Padding is ignored, but wrong lengths are rejected. Reflections, missing
samples and contradictory measurements must remain distinguishable.
This exercise supplies no camera-specific calibration or layout.

The room mirror accepts synthetic observations only. A complete snapshot
establishes state. A gap, lost connection or conflicting duplicate clears
visible state. Older events cannot repair it. A fresh complete snapshot
is required before incremental updates become visible again. Epochs and
sequence numbers are fixture conventions. No appliance behavior is implied.
