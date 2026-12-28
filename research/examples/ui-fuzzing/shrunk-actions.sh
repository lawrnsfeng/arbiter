#!/usr/bin/env bash
# One line per state of the shrunk trace: index, action target, violated properties.
cd "$(dirname "$0")"
"${BOMBADIL:-$HOME/.cache/arbiter/bin/bombadil}" trace out/shrunk --json | jq -c '{i: .index,
  action: (.metadata.action | if type == "object" then (to_entries[0]
    | {(.key): (.value.fingerprint.text_content // .value.fingerprint.id // .value.code)}) else . end),
  violated: [.metadata.violations[].name]}'
