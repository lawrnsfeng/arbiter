# Types first, rules as code: examples (T-80)

Date: 2026-12-30. `sources/` holds the three gatherers' notes (verbatim quotes per source) behind
`research/research-types-first.md`. Tools: Python 3.13.15, mypy 1.13.0 and pytest 8.3.4 (`uvx`), Node 24.19.0, TypeScript 5.7.2
(`npx -p typescript@5.7.2`), ast-grep 0.39.9 (`uvx --from ast-grep-cli==0.39.9`). Every `.out` file starts with the
command and ends with its exit code; nothing is edited.

| Folder / file | Command (run in the folder) | What the output shows |
|---|---|---|
| `py-optional/pytest.out` | `uvx --with pytest==8.3.4 pytest -q -p no:cacheprovider test_users.py` | the happy-path test passes; the unknown-id crash in `notify` is not exercised |
| `py-optional/mypy-strict.out` | `uvx mypy==1.13.0 --strict --no-incremental users.py` | `find_user` returns `User \| None`; mypy rejects `user.email` (`union-attr`), exit 1, without running anything |
| `py-optional/mypy-untyped.out` | `uvx mypy==1.13.0 --no-incremental users_untyped.py` | the same bug with no annotations: mypy says "no issues" |
| `py-optional/mypy-untyped-checked.out` | same with `--check-untyped-defs` | still silent: an unannotated function returns `Any`, so the checker has nothing to check |
| `ts-states/tsc.out` | `npx -y -p typescript@5.7.2 tsc --strict --noEmit --target es2022 loose.ts union.ts` | `loose.ts` compiles although it builds a state that is loading, has data and has an error; in `union.ts` that state is rejected (the `@ts-expect-error` is consumed) and the new `cancelled` state fails at `assertNever` (TS2345), exit 2 |
| `ts-states/node-loose.out` | `node --experimental-strip-types --no-warnings loose.ts` | the loose type runs: the impossible state prints `loading` (its data and error are dropped) and `{loading: false}` prints `got undefined` |
| `lint-rule/test.out` | `uvx --from ast-grep-cli==0.39.9 ast-grep test --skip-snapshot-tests` | the project rule fires on 3 bad cases and stays silent on 3 good ones |
| `lint-rule/scan.out` | `uvx --from ast-grep-cli==0.39.9 ast-grep scan src` | one error in `src/deploy.py:7`; the message names the replacement (`sandbox.run` in `src/sandbox.py`) and the note gives the reason; `src/sandbox.py` itself is exempt; exit 1 |

The rule in `lint-rule/rules/no-raw-subprocess.yml` encodes a project convention no off-the-shelf linter knows; that
is the case for a rule written as code rather than a sentence in a style guide.
