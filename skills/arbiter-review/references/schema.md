# Output schemas

Reply with exactly one JSON value and nothing else. arbiter validates it. Invalid output gets one retry, then the agent is recorded as failed.
Fields marked "arbiter" are filled in by arbiter; omit them.

## Candidate

Finder agents (`output: findings`, also SPEC) reply with `{"findings": [Candidate, ...]}`. An empty list is a valid answer.

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | string | yes | Repo-relative path. |
| `line` | int | yes | First line of the issue, on the new side. Must fall inside the unit's changed hunks ±3 lines. |
| `end_line` | int | no | Last line, ≥ `line`. |
| `quote` | string | no | The exact text of the first flagged line, copied from the code; arbiter uses it to fix a wrong `line`. Recommended for every finding. |
| `trigger` | string | functional axes | The input or state that makes the defect happen. Write it before `claim`. |
| `evidence_lines` | list of string | yes | ≥1 `"path:line"` you read that supports the claim. Write them before `claim`. |
| `claim` | string | yes | One sentence: what is wrong. |
| `axis` | string | yes | One of `logic edge tests errors resources observability security privacy concurrency api data portability deps performance ops a11y spec` (functional) or `maintainability idiom design docs` (evolvability). |
| `severity` | string | yes | `block`, `should-fix` or `nit`. Evolvability is capped at `should-fix` unless a block-eligible `measure` or a `[block]` repo rule backs it. |
| `type` | string | no | `defect`, `refactor` or `nit`. Default `defect`. |
| `measure` | string | no | Id of an arbiter maintainability fact (`m03`) the finding reports. |
| `cwe` | int | `security`, `privacy` | CWE number, e.g. `89`. |
| `rule` | string | evolvability axes | Canon key (`P8`, `EP3 Item 37`, `C-GOOD-ERR`, `GSD`), repo rule `file#heading`, or a linter rule id. |
| `precedent` | string | no | `"path:line"` in this repo that follows the rule. Evolvability needs `precedent` unless `rule` is a linter id or `measure` names an arbiter fact. |
| `code_judo` | bool | no | `true` only for a pstack code-judo item (A6b). |
| `fix` | string | no | The smallest fix, in one or two sentences. |
| `proof_plan` | object | functional axes | `{"rung": "E1".."E9", "idea": "<how to prove it>"}`. |
| `addresses` | string | no | Requirement id from the Requirements input, e.g. `R2` or `D1`, when the finding puts that requirement at risk. |
| `drift` | bool | no | SPEC only: true for a design-drift finding; arbiter caps it at should-fix. |
| `patches` | list of object | no | At most 2 GitHub-suggestion patches replacing lines `start_line`–`end_line` of `file`: `{"title", "start_line", "end_line", "code"}`, at most 10 lines each. |
| `agent`, `pass`, `group`, `id` | — | arbiter | Filled in by arbiter. |

```json
{"findings": [
  {"file": "src/pager.py", "line": 42, "end_line": 42,
   "quote": "    return items[start:end + 1]",
   "trigger": "page(items=list(range(10)), size=3, n=0) returns 4 items",
   "evidence_lines": ["src/pager.py:42", "src/pager.py:12"],
   "claim": "page() returns one item too many because the slice end is end+1.",
   "axis": "logic", "severity": "block", "type": "defect",
   "fix": "Use items[start:end].",
   "proof_plan": {"rung": "E4", "idea": "Test that page(range(10), 3, 0) has length 3, per the docstring at src/pager.py:12."}}
]}
```

## Vote

The verifier V replies with one Vote object.

| Field | Type | Required | Notes |
|---|---|---|---|
| `verdict` | string | yes | `TRUE_POSITIVE`, `FALSE_POSITIVE` or `PREDATES_CHANGE`. |
| `severity` | string | yes | `block`, `should-fix` or `nit`. Never higher than the finder's severity. |
| `reason` | string | yes | Short reasoning that names the decisive `path:line`. |
| `cited` | list of string | yes | ≥1 `"path:line"` you read. |
| `finding_id`, `lens` | — | arbiter | Filled in by arbiter. |

```json
{"verdict": "FALSE_POSITIVE", "severity": "should-fix",
 "reason": "The only caller at src/api.py:88 validates size > 0 before calling page(), so the empty case cannot occur.",
 "cited": ["src/api.py:88", "src/pager.py:40"]}
```

## Proof

The proof agent P replies with one Proof object. arbiter re-reads exit codes from its own exec log by `exec_id`; exit codes you claim are ignored.

| Field | Type | Required | Notes |
|---|---|---|---|
| `rung` | string | yes | `E1` … `E9`; must be in the run's ALLOWED_RUNGS. |
| `oracle_source` | string | E4, E6 | `path:line` of the spec, docstring, type or caller that defines correct behaviour, or a spec quote. |
| `before` | object | yes | `{"exec_id": str, "cmd": str, "exit_code": int, "output_excerpt": str}` from `arbiter sandbox exec`. |
| `after` | object | E4 | Same shape; the run with the minimal fix applied. |
| `artifact` | string | no | Path of the proof file or log under `RUN/proofs/` or `RUN/wt/arbiter_proofs/`. |
| `result` | string | yes | `confirmed`, `not_reproduced` or `error`. |
| `finding_id` | — | arbiter | Filled in by arbiter. |

```json
{"rung": "E4", "oracle_source": "src/pager.py:12 docstring: returns at most size items",
 "before": {"exec_id": "x0007", "cmd": "uv run pytest -q arbiter_proofs/test_arbiter_proof_f03.py", "exit_code": 1, "output_excerpt": "AssertionError: assert 4 == 3"},
 "after": {"exec_id": "x0008", "cmd": "uv run pytest -q arbiter_proofs/test_arbiter_proof_f03.py", "exit_code": 0, "output_excerpt": "1 passed"},
 "artifact": "RUN/wt/arbiter_proofs/test_arbiter_proof_f03.py", "result": "confirmed"}
```

## Intent

The intent agent A0 replies with one Intent object.

| Field | Type | Required | Notes |
|---|---|---|---|
| `claims` | list of string | yes | Each behaviour the change claims to deliver, one per item. May be empty. |
| `spec_source` | string | yes | Path or issue ref the claims came from, or `none`. |
| `threat_model_path` | string | yes | Path of the repo's threat model, or `none`. |
| `unit_notes` | object | yes | Unit id → one-line risk note, for `plan_required` units. May be `{}`. |
| `threat_model_draft` | string | no | Markdown using the threat-model template headings. Give it only when the inputs contain no threat model. arbiter writes it to `RUN/THREAT_MODEL.draft.md`. |

```json
{"claims": ["page() returns at most size items", "adds --page-size CLI flag"],
 "spec_source": "docs/specs/paging.md",
 "threat_model_path": "none",
 "unit_notes": {"u02": "Changes the SQL paging query used by the public /items endpoint."},
 "threat_model_draft": "## Assets\nItem records in SQLite.\n## Entry points\nCLI `items list`.\n## Trust boundaries\nCLI user → process.\n## Trusted inputs\nCLI flags, env vars.\n## In-scope classes\nSQL injection, path traversal.\n## Out-of-scope classes\nDoS.\n## DoS policy\nOut of scope: local CLI."}
```

## Decision

The decision agent DECIDE replies with one Decision object. Finding ids are the `id` values in the Findings input.

| Field | Type | Required | Notes |
|---|---|---|---|
| `summary` | string | yes | The merge decision in at most 300 characters. |
| `next_action` | string | yes | What the author should do next, at most 200 characters. |
| `links` | object | yes | Finding id → requirement id (`R2`, `B1`) it puts at risk, or `null`; only for findings without `addresses`. May be `{}`. |
| `dismiss` | list of object | yes | `{"id", "reason"}` for should-fix, verify or optional findings that would not change a merge decision or are clearly wrong. May be empty. |
| `challenge` | list of object | yes | `{"id", "reason"}` for must-fix findings you doubt; they stay must-fix. May be empty. |
| `missed` | list of object | yes | At most 3: `{"file", "line", "axis", "claim", "addresses"}` on changed lines. May be empty. |

```json
{"summary": "Blocks on the proven off-by-one in page(); the rest is minor.",
 "next_action": "Fix #1, then answer the should-fix item.",
 "links": {"f002": "R1"},
 "dismiss": [{"id": "f004", "reason": "Style preference with no effect on behaviour."}],
 "challenge": [],
 "missed": [{"file": "src/pager.py", "line": 50, "axis": "edge", "claim": "size=0 divides by zero.", "addresses": "R1"}]}
```

## Machine

The state-machine extractor ST replies with one Machine object for the one target in its inputs. arbiter checks it
strictly; an invalid object is retried once, then the target is reported incomplete.

| Field | Type | Required | Notes |
|---|---|---|---|
| `target` | string | yes | The target id from the inputs (`s01`). |
| `stateless` | bool | yes | True only when the target reads and writes no state that outlives one call. |
| `stateless_reason` | string | when `stateless` | Why no state outlives a call. |
| `machine` | object or null | when not `stateless` | `null` or absent when `stateless` is true. |
| `machine.name` | identifier | yes | `[A-Za-z][A-Za-z0-9_]*`, at most 40 characters; every name in the machine is unique. |
| `machine.variables` | list | yes | 1–8 of `{"name", "domain", "init", "code", "observe"}`: `domain` 2–12 unique strings (no `"`, `\` or newline, at most 60 characters); `init` a non-empty subset of `domain`; `code` the `path:line` where the state lives (a target file, or another file of the repo in the same language when a collaborator holds the state). |
| `machine.variables[].observe` | object | no | Python and TypeScript targets. `{"expr", "map"}`: how the test tracer reads the variable. Python `expr` is `self.a(.b)*`, `name(.b)*`, `len(<one of those>)` or `<one of those> is None`; TypeScript `expr` is `this.a(.b)*`, `<that chain>.length` or `<that chain> === null`. `map` turns observed keys into domain values: `repr(v)` (`"False"`, `"'paid'"`), `"Cls.NAME"` for an enum member, a decimal or `"N+"` (N or more) for `len`; for TypeScript, `JSON.stringify(v)` (`"false"`, `"\"paid\""`, `"null"`, `"undefined"`; an enum member is its JSON value), `"true"`/`"false"` for `=== null`, a decimal or `"N+"` for `.length`. It must cover every value the code compares the same expression to ("Distinctions the code makes"). |
| `machine.actions` | list | yes | 1–30 of `{"name", "code", "call", "guard", "guard_enforced", "effect", "branches"}`. `call`: the qualified name of the function whose call performs the action (`Order.pay`), defined in one of the target's files. `guard`: list of `{"var", "in"}`, `in` a non-empty subset of the variable's domain (empty list = always enabled). `guard_enforced`: true when the code tests the guard before the effect (a branch that selects this effect, or a raise/return when it fails); false only for a precondition the code never tests. `effect`: at least one `{"var", "to"}`, at most one per variable, `to` in the domain. `branches`: the branch ids this action implements. `code`: `path:line` in a target file; a concurrent target needs an action citing every listed boundary. |
| `machine.invariants` | list | yes | 0–20 of `{"name", "forbid", "source"}`: the invariant is broken in any state where every `forbid` condition holds; `source` quotes the stated contract it comes from. |
| `machine.liveness` | list | no | 0–10 of `{"name", "when", "then", "fair", "source"}`: always, a state where every `when` condition holds is followed by one where every `then` condition holds, under weak fairness of the `fair` actions. `when` and `then` are non-empty condition lists; `fair` names actions; `source` quotes the stated contract. |
| `machine.steps` | list | no | 0–10 action properties `{"name", "when", "then", "source"}`: no action may go from a state where every `when` condition holds to one where every `then` condition holds (TLA+ `[][(when) => ~(then)']_vars`). `when` and `then` are non-empty condition lists; `name` is unique among the machine's names; `source` quotes the stated contract. |
| `branch_map` | list | yes | `{"branch", "stateless"}` for each branch id that no action lists, with the reason it changes no state. Each branch id appears exactly once across actions and `branch_map`. |

```json
{"target": "s01", "stateless": false, "stateless_reason": "",
 "machine": {"name": "Order",
  "variables": [{"name": "paid", "domain": ["false", "true"], "init": ["false"], "code": "shop/order.py:6",
                 "observe": {"expr": "self.paid", "map": {"False": "false", "True": "true"}}},
                {"name": "shipped", "domain": ["false", "true"], "init": ["false"], "code": "shop/order.py:7"}],
  "actions": [{"name": "pay", "code": "shop/order.py:12", "call": "Order.pay", "guard": [{"var": "shipped", "in": ["false"]}],
               "guard_enforced": true, "effect": [{"var": "paid", "to": "true"}], "branches": ["b1"]},
              {"name": "ship", "code": "shop/order.py:17", "call": "Order.ship", "guard": [{"var": "paid", "in": ["true"]}],
               "guard_enforced": true, "effect": [{"var": "shipped", "to": "true"}], "branches": ["b2"]}],
  "invariants": [{"name": "ShippedIsPaid", "forbid": [{"var": "shipped", "in": ["true"]}, {"var": "paid", "in": ["false"]}],
                  "source": "shop/order.py:1 \"a shipped order is always paid\""}]},
 "branch_map": []}
```

## MachineVerdict

The state-machine judge SJ replies with one MachineVerdict object for the one target in its inputs.

| Field | Type | Required | Notes |
|---|---|---|---|
| `target` | string | yes | The target id from the inputs. |
| `faithful` | bool | yes | True exactly when `defects` is empty. |
| `defects` | list | yes | `{"kind", "detail", "code"}`: `kind` one of `missing_variable`, `missing_action`, `wrong_guard`, `wrong_effect`, `wrong_invariant`, `wrong_stateless`, `over_abstraction`, `missing_interleaving`, `wrong_step`; `detail` a non-empty sentence; `code` the `path:line` that shows it. |

```json
{"target": "s01", "faithful": false,
 "defects": [{"kind": "wrong_guard", "detail": "ship() raises when paid is false, so guard_enforced must be true.",
              "code": "shop/order.py:16"}]}
```
