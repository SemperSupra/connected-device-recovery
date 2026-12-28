#!/usr/bin/env bash
set -euo pipefail
bin="$PWD/craft-anything/target/release/craft-anything-cli"
"$bin" --version
"$bin" plugins-add --id cdr_sensor --name "CDR sensor" --command python3 \
    --args "$PWD/harness/craft/provider.py" | tee registered.json
grep -q '"asks_before_each_call": true' registered.json
"$bin" --allow-run plugins-refresh --id cdr_sensor > refreshed.json
grep -q '"observe"' refreshed.json
if "$bin" --allow-run cdr-sensor-observe --subject owned-synthetic-level > refusal.log 2>&1; then
    exit 1
fi
grep -q 'Clean room runs none of them' refusal.log
"$bin" --deep --allow-run cdr-sensor-observe --subject owned-synthetic-level > sensor-evidence.json
python3 -m harness.craft.check sensor-evidence.json
python3 -c 'import json; print("CDR_RECEIPT", json.dumps(json.load(open("sensor-evidence.json")),separators=(",",":")))'
