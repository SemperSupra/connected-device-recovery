# Profile continuity replay

Use this offline experiment to check whether a cached selection can survive
a catalog refresh. Only an unambiguous exact match in the same live session
with the same complete control definition retains the selection. Clearing
it is sticky. A caller must explicitly select again. A retained selection
never authorizes hardware operation.

Run from the root with Python 3.11+ and its standard library.

~~~sh
python -B -m harness.ble.continuity --json
python -B -m unittest discover -s tests -p test_continuity.py -v
~~~

The example lamp has six independently varied binary factors. Every one
of the 64 combinations runs. The unchanged case alone should retain.
The name/key baseline wrongly retains 15 cases. A mismatch or a changed
baseline exits nonzero. These are exhaustive fixture counts, not field rates.

Pass all control-relevant fields as a sorted, immutable tuple of distinct
name and nonempty string value pairs. Do not silently drop missing fields.
Unknown session continuity is treated as lost. Callers must feed the returned
selection into the next refresh. The tests cover reordered catalogs,
invalid inputs and restoring an older catalog after clearance.

## Operations

[GitHub Actions](https://github.com/SemperSupra/connected-device-recovery/actions/workflows/profile-continuity.yml) runs a fresh
Linux and Windows job on changes and Tuesdays at 06:23 UTC. No installation,
secrets, services, artifacts or caches are required. No inputs accept device
data. Jobs time out after five minutes. Local work ends when Python exits.

~~~sh
gh workflow run profile-continuity.yml --ref main
gh run list --workflow profile-continuity.yml --limit 5
gh run view RUN_ID --log
gh run cancel RUN_ID
~~~

To suspend future runs use gh workflow disable profile-continuity.yml and
to resume use gh workflow enable profile-continuity.yml. Check the latest
default-branch revision, both jobs and the JSON before accepting an update.
A skipped, missing or cancelled run supplies no acceptance evidence.
Review action SHA changes in a PR and rerun before promotion. Revert the
specific change by PR if the prior inputs still pass. Keep this workflow
synthetic and standard-hosted only.
