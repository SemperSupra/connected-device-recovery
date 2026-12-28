# Campaign contracts

Connected Device Recovery (CDR) owns campaign questions, evidence interpretation,
unknowns, safety boundaries, and conclusions. Analysis systems such as Android
Artifact Recovery (AAR), local harnesses, emulators, and Agent Dispatch remain
capability providers.

The campaign contract intentionally stays small:

- `campaign.yaml` identifies the stable campaign, targets, providers, oracle
  exposure, authority, safety boundaries, consumers, and historical evidence.
- root-level worksets identify executable work and dependencies for one campaign.
- external implementations are evidence/oracles, not automatic truth.
- `evaluator_only` oracles remain unavailable to a recovery actor until the
  recovery result is sealed when a blind qualification is required.
- registration does not authorize execution; campaign status and work-item state
  remain separate.
- campaign-specific evidence is not copied out of its authoritative repository
  merely to change ownership.

The generic validator checks schema conformance, campaign references, duplicate
work-item IDs, and `blocked_by` references. It deliberately does not implement a
scheduler or execution engine.

## Inspect the current work

Run from the root with PyYAML 6 and jsonschema 4. Use the same command with
your own campaign and workset roots in a venue appropriate to their sensitivity.

```sh
python tools/validate_campaign_state.py --campaign-root fixtures/campaign-contract/campaigns --workset-root fixtures/campaign-contract/worksets --frontier text
```

Use `--frontier json` for automation or agents. The cdr-frontier/v1 response
counts campaign lifecycle states, worksets and work statuses. It lists items
whose own status is outside the workset's continue_on set and whose local
blocked_by entries all meet it. Always identify an item by campaign, workset
and item together. Review the owner, lifecycle, status, placement and exit
condition. External gates remain authoritative, including for a locally
unblocked item. A BLOCKED or PARTIAL item stays that way. Never dispatch
from this view. The report can contain private text and inherits input
sensitivity.

A validation failure returns exit 1 with diagnostics on stderr and no report.
Checks include duplicate identities, missing local references, cycles and
READY, READY_LOCAL or READY_NONLOCAL items with incomplete prerequisites.
Without the option the existing validation output is unchanged.
