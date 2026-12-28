# Verify a stored bundle without extraction

Use this check when an authorized source already supplies the exact byte
length and SHA-256 of a stable ZIP and the SHA-256 of one expected member.
Obtain these pins independently of the file under test. Keep descriptors,
input paths and results within the same data boundary as the bundle.

From the repository root with Python 3.10 or later, run

```sh
python -m tools.check_bundle bundle.zip descriptor.json
```

The descriptor is a JSON object with exactly three fields.

| Field | Required value |
| --- | --- |
| bytes | Positive integer size of the complete archive, at most 2 GiB |
| bundle_sha256 | 64 lowercase hexadecimal digits for the complete ZIP |
| member_sha256 | 64 lowercase hexadecimal digits for the intended nonempty payload |

The checker reads the whole archive first. It then streams each member in
chunks of at most 1 MiB. It accepts stored files only, with at most 4,096
entries and no ambiguous names. The ZIP directory uses additional memory.
Use stable, trusted storage. No files are extracted and no archive content
is executed. A match says nothing about inner file formats, rights, actor
admission or whether a local copy may be deleted.

Automation and agents should require exit 0 and a bundle-check/v1 result of
MATCH. A rejection returns exit 1 and a reason. Missing or invalid arguments
return exit 2. Never substitute an inferred member or rewrite a pin after a
mismatch. Verify that the actual consumer independently checks its input.

The [synthetic workflow](../.github/workflows/bundle-check.yml) tests a
64 MiB payload on Linux, Windows and macOS. Its memory check measures traced
Python allocations on this fixture only. It also checks that the directory
contains only the original bundle after validation.
