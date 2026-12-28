# Connected Device Recovery

Reusable tooling, schemas, sanitized fixtures, recovered specifications, and qualification outputs for understanding and interoperating with connected-device ecosystems.

This is the public/build/deploy counterpart to the private development effort. Proprietary artifacts, credentials, account/session material, private captures, and unsanitized evidence do not belong here.

[Try the offline synthetic sensor](docs/synthetic-sensor.md) for human-readable replay, JSON receipts and cross-platform qualification.

[Run the synthetic profile refresh experiment](docs/profile-continuity.md) locally or on disposable CI runners.

## Relationship to Android Artifact Recovery

Connected Device Recovery may use `SemperSupra/android-artifact-recovery` for APK/DEX/native extraction, artifact normalization, version differencing, and Android instrumentation. AAR remains an independent capability provider rather than the owner of device-specific investigations.

## Method

```
external knowledge
      ↓
assertion
      ↓
controlled reproduction
      ↓
qualified known-space
      ↓
behavioral delta
      ↓
relevant unknown
      ↓
smallest discriminating experiment
      ↓
new qualified knowledge
      ↓
fixture / specification / upstream contribution
```

The project favors bounded experiments, provenance, negative results, and upstream contribution over independent reimplementation.

[Check a pinned stored ZIP without extracting its contents](docs/bundle-check.md).

[Replay synthetic peripheral discovery and reconnection](harness/ble/README.md#virtual-peripheral-lifecycle).

[Check synthetic thermal frames and room state transitions](harness/offline/README.md).
