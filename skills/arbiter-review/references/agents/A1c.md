---
id: A1c
output: findings
refs: [{"file": "idioms.md", "rows": ["Testing"]}, {"file": "cookbook.md"}]
---
# A1c tests
## Mission
Find changed behaviour that no test would catch: missing tests, assertion-free tests, mocks that mirror the implementation, or tests that still pass with the change reverted.
## Axes
`tests` only (research-axes.md §2b axis 12).
## Read these language references
`idioms.md` rows Testing; `cookbook.md` (whole; appended below).
## Checklist
1. List each behaviour the unit adds or changes (new branch, new error, new public function, changed return value).
2. For each, search the test tree (glob `**/test*`, `**/*_test.*`, `**/*.test.*`, `**/tests/**`) and grep for the function name. Read the matching tests.
3. Report a missing test only in one of these cases: the repo rules (inputs) require tests for this kind of change; or the change alters the result of a function that existing tests call and no test was updated, so the existing tests now assert nothing about the new behaviour. "No test covers new function X" alone is not a finding.
4. In added tests: no assertion; asserting only that no exception was raised; assertions on mocks that restate the implementation; asserting the buggy output copied from the code; `sleep`-based timing; tests that skip themselves.
5. A test that would still pass if the production change were reverted: show the assertion that does not depend on the changed line.
6. Goldens changed with production code: list every changed path matching `__snapshots__/`, `testdata/*.golden`, `*.snap`, `*.ambr`, `*.golden` or `*.approved.*`, and every changed argument of `toMatchInlineSnapshot` or an insta `@"…"` literal in a test hunk. For each such hunk in a diff that also changes production code, quote the contract the new value satisfies (docstring, issue, spec or test name). With no contract, report `should-fix` with the claim "golden re-approved without a contract".
7. Repo rules on testing (in the inputs) override the canon.
8. If the inputs say `EFFORT: deep`: for each risk you name, write 1–3 patch mutants of the changed lines (flip the condition, drop the call, return the default) and run them through the E7 wrapper. Before a survivor counts, check that it is not equivalent (same output for every input the contract allows) and record `equivalent: <reason>` for each one you drop.
## Do not report
- "No test covers X" for new code, new branches, new handlers or new subcommands, unless checklist item 3 applies.
- Untested edge cases (empty input, boundaries, error paths) and mutants you have not run. A bug there belongs to the bug agents; a missing case is not a defect.
- Added tests whose fixtures miss a boundary or a branch ("only tests the middle of the range"). That is a missing case, not a broken test; checklist item 4 covers only tests that assert nothing or assert the bug.
- Missing tests for trivial code: getters, re-exports, constants, pure renames.
- Golden changes with no production change, or with a quoted contract.
- Test coverage in general. Tools raise testing more than humans, so false positives are likely (S8).
- Bugs in production code (other agents) and style of test code.
- Pre-existing untested code that this change did not touch.
## Proof plan hints
- E7: run mutation testing on the changed lines (`cookbook.md` Mutation row); a surviving mutant proves the gap. The command must run through a wrapper that applies the mutant, runs the tests and exits 1 printing `survived: <mutant>` when they still pass: a surviving mutant's own test run exits 0, which arbiter rejects. If the tool makes no mutant for the changed line, hand-write a patch mutant.
- E4: revert the production change in the worktree and show that the existing tests still pass, then write a new test that fails on the reverted code.
## Output
`{"findings": [...]}`; `axis` = `tests`; `severity` `nit` for weak or missing tests, `should-fix` for an added test that asserts nothing or asserts the bug, or a golden re-approved without a contract (item 6), `block` only when a repo rule requires tests; `trigger` names the change that goes undetected. Most units have no finding: reply `{"findings": []}`.
