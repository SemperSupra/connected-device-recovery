#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import Counter
import graphlib
import json
import pathlib
import sys

import jsonschema
import yaml


def load(path: pathlib.Path):
    with path.open("r", encoding="utf-8") as fh:
        if path.suffix == ".json":
            return json.load(fh)
        return yaml.safe_load(fh)


def validate_documents(campaign_root: pathlib.Path, workset_root: pathlib.Path,
                       campaign_schema: pathlib.Path, workset_schema: pathlib.Path, *, report=None) -> list[str]:
    errors: list[str] = []
    cs = load(campaign_schema)
    ws = load(workset_schema)

    campaigns: dict[str, pathlib.Path] = {}
    lifecycle = {}
    worksets = set()
    counts = Counter()
    frontier = []
    if report is not None:
        report.clear()
    for path in sorted(campaign_root.glob("*/campaign.yaml")):
        try:
            doc = load(path)
            jsonschema.validate(doc, cs)
            cid = doc["id"]
            if cid in campaigns:
                errors.append(f"duplicate campaign id {cid}: {campaigns[cid]} and {path}")
            else:
                campaigns[cid] = path
                lifecycle[cid] = doc.get("status", "UNKNOWN")
        except Exception as exc:
            errors.append(f"{path}: {exc}")

    if not campaigns:
        errors.append(f"no campaign manifests found under {campaign_root}")

    for path in sorted([*workset_root.glob("*.yaml"), *workset_root.glob("*.yml")]):
        try:
            doc = load(path)
            jsonschema.validate(doc, ws)
            campaign = doc["campaign"]
            if campaign not in campaigns:
                errors.append(f"{path}: unknown campaign {campaign!r}")

            identity = (campaign, doc["id"])
            if identity in worksets:
                errors.append(f"{path}: duplicate workset identity {identity}")
            worksets.add(identity)
            ids = [item["id"] for item in doc["work"]]
            if len(ids) != len(set(ids)):
                errors.append(f"{path}: duplicate work item id")
            known = set(ids)
            graph = {item["id"]: item.get("blocked_by", []) for item in doc["work"]}
            try:
                graphlib.TopologicalSorter(graph).prepare()
            except graphlib.CycleError as cycle:
                errors.append(f"{path}: dependency cycle {' -> '.join(cycle.args[1])}")
            statuses = {item["id"]: item["status"] for item in doc["work"]}
            allowed = doc["policy"]["continue_on"]
            if isinstance(allowed, str):
                allowed = [allowed]
            for item in doc["work"]:
                counts[item["status"]] += 1
                deps = graph[item["id"]]
                if (report is not None and item["status"] not in allowed
                        and all(statuses.get(dep) in allowed for dep in deps)):
                    execution = item.get("execution")
                    placement = execution.get("placement_state") if isinstance(execution, dict) else None
                    frontier.append({
                        "campaign": campaign, "lifecycle": lifecycle.get(campaign, "UNKNOWN"),
                        "workset": doc["id"], "item": item["id"], "status": item["status"],
                        "owner": doc.get("owner_issue"), "title": item["title"],
                        "placement": placement, "exit": item["exit"],
                    })
                for dep in deps:
                    if dep not in known:
                        errors.append(f"{path}: {item['id']} blocked_by unknown item {dep}")
                    elif (item["status"] in {"READY", "READY_LOCAL", "READY_NONLOCAL"}
                          and statuses[dep] not in allowed):
                        errors.append(f"{path}: {item['id']} requires {dep} in {allowed}, got {statuses[dep]}")
        except Exception as exc:
            errors.append(f"{path}: {exc}")
    if report is not None and not errors:
        report.update(schema="cdr-frontier/v1", execution_authority="NONE",
                      campaigns=dict(Counter(lifecycle.values())), worksets=len(worksets),
                      statuses=dict(counts), frontier=frontier)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign-root", required=True)
    ap.add_argument("--workset-root", required=True)
    ap.add_argument("--campaign-schema", default="schemas/campaign.schema.json")
    ap.add_argument("--workset-schema", default="schemas/workset.schema.json")
    ap.add_argument("--frontier", choices=["text", "json"],
                    help="Show unresolved items with satisfied local prerequisites. Grants no execution authority.")
    args = ap.parse_args()
    report = {} if args.frontier else None

    errors = validate_documents(
        pathlib.Path(args.campaign_root),
        pathlib.Path(args.workset_root),
        pathlib.Path(args.campaign_schema),
        pathlib.Path(args.workset_schema), report=report,
    )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.frontier == "json":
        print(json.dumps(report, sort_keys=True))
    elif args.frontier == "text":
        print("Local dependencies satisfied. Verify external gates before execution.")
        for row in report["frontier"]:
            print(f"{row['campaign']} / {row['workset']} / {row['item']}  "
                  f"{row['lifecycle']}  {row['status']}  {row['title']}")
            print(f"  Owner {row['owner'] or 'unknown'}  Placement {row['placement'] or 'unspecified'}")
            print(f"  Exit {row['exit']}")
    else:
        print("campaign-state-validation=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
