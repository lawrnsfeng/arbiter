# Python command cookbook

`V` = verified in the source column. `†` = from memory. Every command runs in the sandbox from §4.

| Task | Command |
|---|---|
| **Enumerate modules** | `grimp.build_graph('pkg')`, then `.modules` and `.find_children()` V (S35) |
| **Dependency graph** | grimp `find_upstream_modules` / `find_downstream_modules` / `find_matching_direct_imports("a.* -> b.*")` V (S35). `pydeps` †. `import-linter` (`lint-imports`) † |
| **Graph-agnostic** | `codegraph impact <sym> --depth 2 --json`; `codegraph affected <files>`; `codegraph cycles` V (S10) |
| **Single test** | `pytest path/test_x.py::test_name -x` † |
| **Property testing** | Hypothesis `@given(st.integers())` with `@settings(derandomize=True, database=None)` so the run repeats †. Save the shrunk `Falsifying example` as an E4 test `test_arbiter_proof_<id>`. CrossHair for a function with PEP 316 contracts: `crosshair check --analysis_kind=PEP316 mod.fn` (exit 1 and `error: false when calling` on a counterexample); replay the counterexample as a concrete call (E3 snippet or E4 test) |
| **Stateful property** | Hypothesis `RuleBasedStateMachine`: one `@rule` per operation, `@precondition` for guards, `@invariant` checked after every step, `TestX = X.TestCase` † |
| **Fuzzing** | atheris: `with atheris.instrument_imports(): ...`, `atheris.Setup(sys.argv, f)`, `atheris.Fuzz()` V (S42); `-max_total_time=60`. Replay a find: `python fuzz.py crash-<id>`, then copy the input into an E4 regression test † |
| **Mutation (test strength)** | Diff-scoped: `cosmic-ray init cfg.toml s.sqlite && cr-filter-git s.sqlite && cosmic-ray exec cfg.toml s.sqlite` †. Fallback `mutmut run "pkg.mod.func*"`, then `mutmut browse` V (S42). E7 needs a non-zero exit on survival, so run each surviving or hand-written patch mutant through a wrapper: `sh -c 'git apply M.patch || exit 2; pytest -q -x <tests>; s=$?; git apply -R M.patch; [ $s -eq 0 ] && { echo "survived: M.patch"; exit 1; }; exit 0'`. Report only survivors on changed lines, ≤1 per line; skip logging, time and message-string mutants |
| **Golden replay** | `git checkout <base> -- <golden paths>`, run that snapshot test without `--snapshot-update` (`pytest <test>`): it must fail showing the hidden diff. Then `git checkout HEAD -- <golden paths>` † |
| **Sanitizer / race** | `python -X dev` (faulthandler, ResourceWarning, asyncio debug, malloc debug hooks) plus `-X tracemalloc=5` for allocation sites V (S33) |
| **Interleaving replay** | Race tools stay silent on a lock-protected check-then-act. Force the order instead: a fake dependency whose futures the test settles in the counterexample's order under `asyncio`, then assert the invariant. A seeded simulation runs twice with the same seed; both runs must print the same trace † |
| **Type checker as oracle** | `pyright --strict` † / `mypy --strict` † |
| **SAST** | `semgrep scan --config p/python --baseline-commit $BASE --dataflow-traces --json` V (S32). `bandit -r` † |
| **API break** | `griffe check -s src pkg -a <base-ref>` V (S40). Schemas (base file from `git show <base>:<path>`): `oasdiff breaking <base-file> <head-file> --fail-on ERR`; `buf breaking --against '.git#ref=<base>'`; `graphql-inspector diff <base-file> <head-file>` † |
| **Benchmark** | `pytest --benchmark-autosave`, then `--benchmark-compare --benchmark-compare-fail=mean:5%` V (S43) |
| **e2e** | pytest + containers † |
| Lint gate | `uv run ruff check --output-format=concise <files>` (when ruff is a project dependency); otherwise `ruff check --output-format=concise <files>` via the cached tool, only when `[tool.ruff]` exists |
| Type gate | `uv run mypy` (when `[tool.mypy]` exists) / `uv run pyright` (when `[tool.pyright]` exists) |
| Test gate | `uv run pytest -q -x <selected>` |
| Analyzers | `bandit -f json -r <files>`; `semgrep scan --config p/python --baseline-commit <base> --json --dataflow-traces --metrics=off` |
