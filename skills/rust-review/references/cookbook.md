# Rust command cookbook

`V` = verified in the source column. `†` = from memory. Every command runs in the sandbox from §4.

| Task | Command |
|---|---|
| **Enumerate modules** | `cargo metadata --format-version 1 --no-deps` (`packages`, `targets`, `workspace_members`) V (S34). `cargo modules structure` V (S38) |
| **Dependency graph** | `cargo metadata` `resolve` graph V. `cargo modules dependencies --lib --acyclic` (cycle error) V (S38) |
| **Graph-agnostic** | `codegraph impact <sym> --depth 2 --json`; `codegraph affected <files>`; `codegraph cycles` V (S10) (avoid rust-analyzer per your rules) |
| **Single test** | `cargo test test_name -- --exact` † |
| **Property testing** | `proptest! { ... }` †. quickcheck †. Keep the `proptest-regressions/` entry and save the shrunk input as an E4 test `arbiter_proof_<id>`. Kani, only when the crate already builds with it: `cargo kani --harness <h>` (`VERIFICATION:- FAILED` on a counterexample); replay the counterexample as a concrete call (E3 snippet or E4 test) |
| **Stateful property** | `proptest-state-machine`: a `ReferenceStateMachine` model plus a `StateMachineTest` that applies each transition to the real value and checks the invariant † |
| **Fuzzing** | `cargo fuzz init` / `add <t>` / `run <t> -- -max_total_time=60` (init/add/run V S42; the time flag †). Replay a find: `cargo fuzz run <t> <artifact file>`, then copy the input into an E4 regression test |
| **Mutation (test strength)** | `cargo mutants --in-diff <(git diff base)` V (S29). Edits to test code alone yield no mutants. E7 needs a non-zero exit on survival, so run each surviving or hand-written patch mutant through a wrapper: `sh -c 'git apply M.patch || exit 2; cargo test; s=$?; git apply -R M.patch; [ $s -eq 0 ] && { echo "survived: M.patch"; exit 1; }; exit 0'`. Report only survivors on changed lines, ≤1 per line; skip logging, time and message-string mutants |
| **Golden replay** | `git checkout <base> -- <snapshots paths>`, run `cargo insta test` without accepting: it must fail showing the hidden diff. Then `git checkout HEAD -- <paths>` † |
| **Sanitizer / race** | `cargo +nightly miri test` catches UB, data races and leaks on executed paths. "No UB found" does not mean sound. No networking or most FFI. V (S27). `RUSTFLAGS=-Zsanitizer=thread cargo +nightly test -Zbuild-std --target x86_64-unknown-linux-gnu` V (S28) |
| **Interleaving replay** | Miri and TSan stay silent on a mutex-protected check-then-act. Force the order instead: `loom::model` (all interleavings) or `shuttle::check_random(f, iters)` with a fixed seed, then assert the invariant. A seeded simulation runs twice with the same seed; both runs must print the same trace † |
| **Type checker as oracle** | `cargo clippy --all-targets -- -D warnings` † |
| **SAST** | semgrep V. `cargo geiger` † (unsafe census). `cargo audit` † |
| **API break** | `cargo semver-checks --baseline-rev <base>` V (S39). Schemas (base file from `git show <base>:<path>`): `oasdiff breaking <base-file> <head-file> --fail-on ERR`; `buf breaking --against '.git#ref=<base>'`; `graphql-inspector diff <base-file> <head-file>` † |
| **Benchmark** | `cargo bench -- --save-baseline main`, then `-- --baseline main` (criterion) V (S43) |
| **e2e** | `cargo test --test it` † |
| Lint gate | `cargo clippy --all-targets --locked --message-format=short` |
| Format gate | `cargo fmt --check` |
| Test gate | `cargo test --locked` |
| Analyzers | `cargo deny check` (when `deny.toml` exists); `semgrep --config p/rust` |
