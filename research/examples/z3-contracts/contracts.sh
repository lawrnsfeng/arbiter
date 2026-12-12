#!/usr/bin/env bash
# Regenerates the contract-checker outputs (*.out) beside each input. Run from this directory.
# Needs: /tmp/z3-contracts-venv (crosshair-tool, deal, deal-solver), ~/.cache/arbiter/bin/z3, node >= 23.6,
# cargo-kani at $KANI (default /tmp/zc-kani/bin/cargo-kani), theoremts-cli 0.11.0 at $THEOREM
# (default /tmp/zc/tsthm/node_modules/.bin/theorem, from `npm install -D theoremts@0.11.0 theoremts-cli@0.11.0`). Kani builds into $CARGO_TARGET_DIR (default /tmp/zc-target).
V=/tmp/z3-contracts-venv/bin
Z3=~/.cache/arbiter/bin/z3
KANI=${KANI:-/tmp/zc-kani/bin/cargo-kani}
THEOREM=${THEOREM:-/tmp/zc/tsthm/node_modules/.bin/theorem}
export CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-/tmp/zc-target}
run() { local out=$1; shift; local t0; t0=$(date +%s.%N); "$@" > "$out" 2>&1; local rc=$?
  printf '%s exit %d, %.2fs\n' "$out" "$rc" "$(echo "$(date +%s.%N) - $t0" | bc)" >> timings.out; }
: > timings.out
(cd crosshair && run bug.out $V/crosshair check --analysis_kind=PEP316 page_bug.py \
  && run fixed.out $V/crosshair check --analysis_kind=PEP316 --per_condition_timeout=10 page_fixed.py \
  && run diff_raw.out $V/crosshair diffbehavior refactor.page_bounds_base refactor.page_bounds_head \
  && run diff_pre.out $V/crosshair diffbehavior refactor_pre.base refactor_pre.head \
  && run diff_domain.out $V/crosshair diffbehavior refactor.base_in_domain refactor.head_in_domain; cat timings.out >> ../timings.out; rm timings.out)
(cd deal && run page.out $V/python -m deal prove deal_page.py \
  && run probe2.out $V/python -m deal prove deal_probe2.py \
  && run unchained.out $V/python -m deal prove deal_page_unchained.py; cat timings.out >> ../timings.out; rm timings.out)
(cd ts && run page_bug.out $Z3 -smt2 page_bug.smt2 \
  && run page_fixed.out $Z3 -smt2 page_fixed.smt2 \
  && run replay.out node replay.ts 11 16 5; cat timings.out >> ../timings.out; rm timings.out)
(cd theoremts && run obj.out $THEOREM verify --strict page_obj.ts \
  && run tuple.out $THEOREM verify --strict page_tuple.ts; cat timings.out >> ../timings.out; rm timings.out)
(cd kani/page_bug && run ../bug.out $KANI -Z function-contracts --output-format=terse \
  && run ../bug_playback.out $KANI -Z function-contracts -Z concrete-playback --concrete-playback=print --output-format=terse; cat timings.out >> ../../timings.out; rm timings.out)
(cd kani/page_fixed && run ../fixed.out $KANI -Z function-contracts --output-format=terse; cat timings.out >> ../../timings.out; rm timings.out)
