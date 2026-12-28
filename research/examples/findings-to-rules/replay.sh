#!/usr/bin/env bash
# Replay the rule over history: scan cal.com at PR 8087's base and head (worktrees from arbiter's eval cache).
set -u
cd "$(dirname "$0")"
R=${CALCOM:-$HOME/relic/arbiter/eval/martian/cache/cal.com}
BASE=ba9688a04a8398c9a8332ee7061bfae2f2efd524
HEAD_=820d7fa87e0c824c5dee8082a33efadb1a2566f7
T=$(mktemp -d)
for rev in "$BASE" "$HEAD_"; do
  git -C "$R" worktree add -q --detach "$T/$rev" "$rev"
  echo "== ${rev:0:12}: ast-grep scan --rule rule.yml --json=stream (hits: file:line)"
  uvx --from ast-grep-cli ast-grep scan --rule rule.yml --json=stream "$T/$rev/packages" \
    | jq -r --arg p "$T/$rev/" '"\(.file | ltrimstr($p)):\(.range.start.line + 1)"' | sort
  git -C "$R" worktree remove --force "$T/$rev"
done
rm -rf "$T"
