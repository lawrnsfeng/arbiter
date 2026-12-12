# Golden and snapshot test examples (T-51)

All runs on 2026-12-12, Linux x64 (WSL2). Each folder has a `run.sh` that copies its inputs to a scratch directory under
`/tmp`, runs every step there, and writes the verbatim outputs (`*.out`) back here. Nothing is installed into arbiter.
Absolute scratch paths are replaced by `<scratch>`; timing columns are stripped from vitest and go output.

Setup for the Python examples: `uv venv /tmp/golden-tests-venv --python 3.13 && uv pip install --python
/tmp/golden-tests-venv/bin/python pytest syrupy` (pytest 9.2.0, syrupy 7.0.4).

| Example | Command | Tool and version | What the output shows |
|---|---|---|---|
| `py-receipt/` | `bash py-receipt/run.sh` | Python 3.13, pytest 9.2.0, syrupy 7.0.4 | `01` records two snapshots. `02`: the snapshot without normalisation fails on the very next run (new UUID and timestamp). `03`: the `path_type` matcher keeps it stable. `04`: a one-word regression (`ROUND_HALF_UP` → `ROUND_DOWN`) is caught, the diff shows `1.01` → `1.00`. `05`: the fix passes. `06`: the same bug with `--snapshot-update` passes, and the golden diff is the only trace. `07`: a test written from the module contract fails on that approved-but-wrong golden. `test_receipt.ambr` is the recorded golden. |
| `ts-vitest/` | `bash ts-vitest/run.sh` (needs network for `npm install`) | vitest 5.1.2, Node 24.19.0 | `01`: with `CI=true` a test without a stored snapshot fails instead of writing one. `02`: a local run writes the first snapshot of buggy code (`"hello-world-"`). `03`: the snapshot passes while a contract test fails: the golden froze the bug. `04`: the fix trips the frozen snapshot. `05`: re-approval with `-u`, the `.snap` diff, then all green. `slug.snap.before` is the frozen buggy golden. |
| `go-golden/` | `bash go-golden/run.sh` | go 1.26.5, standard library only | The `-update` flag idiom of `go/src/cmd/gofmt/gofmt_test.go`. `01` records `testdata/lines.golden`. `02`: a regression that stops doubling quotes inside a quoted CSV field is caught. `03`: the fix passes. |
| `cochange/` | `bash cochange/run.sh` (needs the venv above, `jq`, and `uv` in this repo) | `golden_cochange.py` (this folder), git, pytest/syrupy as above, arbiter at commit `22a7ed1` | `cochange.out`: change A (pure refactor, golden untouched) passes on the old golden. Change B (rounding bug plus re-recorded golden) passes its own tests; the detector flags the co-change and prints the golden hunks; replaying B's code against the base golden fails with the exact behaviour change; the contract test fails. `plan.out`: `arbiter plan` on change B makes one unit of language `other` (the `.ambr` ties `receipt.py` on churn) and schedules only A1a, A1b, A2 and A3; the same bug without the golden (change C) is a `python` unit with A1c and A6a–A6d as well. |
