# Proof-assistant examples (T-58)

All runs on 2026-12-12, Linux x86_64 (WSL2). Outputs (`*.out`) are verbatim; each ends with `exit <code>`.

Tools, installed outside arbiter's dependencies:

- Lean 4.36.0 (`Lean (version 4.36.0, x86_64-unknown-linux-gnu, commit 611c117bfaf7, Release)`) through elan 4.5.0,
  installed with `ELAN_HOME=/tmp/elan sh elan-init.sh -y --no-modify-path --default-toolchain leanprover/lean4:stable`.
  Every Lean command below runs with `export ELAN_HOME=/tmp/elan PATH=/tmp/elan/bin:$PATH`. No Mathlib, no Lake project:
  each file is checked alone with `lean FILE`.
- The Rocq Prover 9.1.1 (OCaml 4.14.2), Docker image `rocq/rocq-prover:9.1`
  (`sha256:9a1e969649a3cc3c6f310d5be5a842e2187384560337c6c0807aba9f8565efba`).
- Node v24.19.0 (`node --test`, native TypeScript type stripping); Python 3.14.4 (stdlib only).

Check times on this machine: `lean OrderFixed.lean` 0.65 s, `lean Spec.lean` 0.56 s (`/usr/bin/time -f %e`).

Toolchain sizes (`sizes.out`, commands inside): the Lean 4.36.0 toolchain is 3.1 GB (`du -sh`); the Rocq image is
1,057,171,864 bytes by `docker image inspect` and 4.59 GB by `docker images` (unpacked on disk).

## 01-order-invariant: prove the state gate's `Order` contract, or get the exact failing case

The `Order` class is arbiter's state-gate fixture (`order.ts`, contract "a shipped order is always paid"). The Lean
files model it as a transition function plus an inductive `Reachable` relation, and try to prove `ShippedPaid` for
every reachable state.

| File | Command | Output | What it shows |
|---|---|---|---|
| `OrderBug.lean` | `lean OrderBug.lean` | `lean-bug.out` | Proof fails, exit 1, with exactly one open goal: `case step.true.true.refund`, from state `{paid := true, shipped := true}`, goal `False`. The same file proves the counterexample `refund_breaks_contract` (pay → ship → refund); its axioms are `[propext]` only. |
| `OrderFixed.lean` | `lean OrderFixed.lean` | `lean-fixed.out` | With `refund` guarded by `shipped`, the same proof script is accepted, exit 0, axioms `[propext]`. |
| `order.ts`, `order.test.ts` | `node --test order.test.ts` | `node-bug.out` | The Lean trace replayed as a node:test test fails: `shipped=true paid=false`, exit 1. |
| `order_fixed.ts` | `ORDER_IMPL=./order_fixed.ts node --test order.test.ts` | `node-fixed.out` | Same test passes on the guarded code, exit 0. |

## 02-cedar-drt: proven model + differential random testing (Cedar's method, in miniature)

`Spec.lean` is an executable model of "do half-open ranges `[lo, hi)` overlap?" with a theorem `overlaps_iff` that the
model returns true exactly when some integer lies in both ranges. `drt.py` sends 2,000 seeded random cases
(`random.Random(16)`, values in -4..4) to the Lean model (`lean --run Spec.lean`) and to a Python version, and
reports disagreements.

| File | Command | Output | What it shows |
|---|---|---|---|
| `Spec.lean` | `lean Spec.lean` | `lean-spec.out` | The theorem checks, exit 0; axioms are Lean's three standard ones. |
| `overlap.py` `overlaps_v1` | `python3 drt.py v1` | `drt-v1.out` | Closed-interval bug: 318 of 2,000 cases disagree, e.g. `a=[1,2) b=[0,1)`; exit 1. |
| `overlap.py` `overlaps_v2` | `python3 drt.py v2` | `drt-v2.out` | The "obvious" fix still disagrees on 99 cases, all with an empty range such as `a=[0,0)`; exit 1. The theorem settles what empty ranges mean. |
| `overlap.py` `overlaps_v3` | `python3 drt.py v3` | `drt-v3.out` | 0 disagreements, exit 0. |

## 03-proof-gate: what a reviewer can check mechanically about a proof

`gate.py FILE THEOREM` appends `#print axioms THEOREM`, runs `lean`, and passes only when `lean` exits 0 and the
theorem uses no axiom outside `propext`, `Classical.choice`, `Quot.sound` (the rule in the Lean reference manual's
"Validating a Lean Proof" page).

| File | Command | Output | What it shows |
|---|---|---|---|
| `Cheat1Sorry.lean`, `Cheat2Axiom.lean`, `Cheat3Vacuous.lean` | `lean FILE` | `lean-cheats.out` | All three exit 0. Only `sorry` prints a warning; the custom axiom and the weakened statement print nothing. |
| all five Lean `inv_reachable` files | `python3 gate.py FILE inv_reachable` | `gate.out` | Fixed: PASS. Bug: FAIL (lean exit 1). `sorry`: FAIL (`sorryAx`). Custom axiom: FAIL (`trust_me`). Cheat 3: **PASS**: its `Reachable` quietly forbids `refund`, so a true but irrelevant theorem is proved. No mechanical check catches a wrong statement. |

## 04-rocq-order: the same model in Rocq (formerly Coq)

| File | Command | Output | What it shows |
|---|---|---|---|
| `OrderFixed.v`, `OrderBug.v`, `OrderAdmitted.v` | `docker run --rm -v "$PWD":/w -w /w rocq/rocq-prover:9.1 sh -c 'rocq --version; for f in OrderFixed.v OrderBug.v OrderAdmitted.v; do echo "== rocq compile $f"; rocq compile $f; echo "exit $?"; done; rm -f *.vo *.vok *.vos *.glob .*.aux'` | `rocq.out` | Fixed: `No more goals.`, `Closed under the global context`, exit 0. Bug: one open goal `true = true -> false = true` after the step to `{paid := false; shipped := true}`, then `Attempt to save an incomplete proof`, exit 1. `Admitted`: exit 0, and only `Print Assumptions` reveals the theorem is an axiom. |
