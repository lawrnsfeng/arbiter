# Benchmarks: datasets, ground truth, scoring and results

All numbers in this file were measured on 2026-11-21 with `arbiter eval`. The raw result files are listed in
§6, and anyone can recompute every figure from them.

## 1. Datasets

### 1.1 Seeded corpus (`eval/seeded/`)

The corpus has 38 small projects: 12 each in Python and TypeScript (8 with a planted defect, 4 clean) and 7 each in
Go and Rust (5 and 2). Cases 10-12 in Python and TypeScript test decisions and design drift
(`10-decision-rejected-rival`, `11-design-drift`, and the clean `12-clean-decision-honoured`).

Later additions: #36 added 11 cases (49 in all, the feedback split of `eval/splits.json`). On 2026-12-23, 15 slop
cases followed: Python 18-24 and TypeScript 17-24. Each plants one deslop-please pattern (module-cycle, tangle,
field-leak, shallow-module, time-in-test), or a form field and link that a refactor dropped (unslop wiring). Each
pattern has a clean twin (§3.18). Four UI cases followed the same day, TypeScript 25-28: plan cards that are
clickable divs and an outline removed from every field, each with a clean twin (buttons with `aria-pressed`, a
`:focus-visible` ring). One review each on 2026-12-23 with default options (§3.18).

Split version 2-0 (2026-12-23) added these 19 cases to the feedback split, which now has 68 cases. The first evolve
cycle on the 49 cases proposed no edit, and their recall had reached 0.905. The 19 cases hold the misses that deslop
used to catch, now that it is out of the review. Dev and held-out are unchanged.

- Each case directory holds a `base/` project that builds and passes its tests, a `change.patch`, and `expected.json`.
- `arbiter eval seeded build` turns a case into a git repository under `eval/results/repos/<lang>-<case>/`.
  - It commits `base/` as the base, applies the patch and commits the head.
  - The commit messages are neutral ("chore: initial project", "feat: extend the project"), so they don't give the bug away to A0 or SPEC.
    A case may set its head commit message in `message.txt`; the decision cases use it to name their spec, as a real commit would.
- Every patch looks like a plausible feature change that carries the bug.
- The project's existing tests still pass after the patch, so the bug is latent and the test gate alone cannot find it.

**Ground truth.** Each bug case's `expected.json` lists entries `{file, line, axes, must, note}`; clean cases list `[]`.
- Line numbers refer to the patched file.
- `must: false` marks a valid but optional finding (Rust 05 has two). It counts as a match when found, but not in the recall denominator.
- Each case author checked that the patch applies, that the tests pass before and after it, and that `sed -n <line>p` shows the bug line.
- Some bugs were also reproduced with throwaway tests:
  - go-01: `Has(6)` panics with an index out of range.
  - go-02: a missing include returns a nil error.
  - go-03: `-race` reports a data race with 4 documents.
  - rust-01: `Addr::parse("h:x")` panics.
  - rust-02: the header says length 1 for a 65541-byte frame.

| Case | Bug (ground truth) | Expected axes |
|---|---|---|
| go-01 | `inventory.go:21` binary search `hi := len(ids)` with `lo <= hi` | logic, edge |
| go-02 | `config.go:29` inner `err :=` shadows the outer error, so `Load` returns nil | errors |
| go-03 | `count.go:19` map written from goroutines without a mutex | concurrency |
| go-04 | `server.go:30` `exec.Command("sh","-c", "ping -c 1 "+host)` from an HTTP query parameter (CWE-78) | security |
| go-05 | `user/user.go:16` producer-side interface + `UserService` stutter; `:35` `GetName` getter; `:47` leftover `u := u` | idiom, design |
| python-01 | `pager/core.py:19` `items[start:end + 1]` | logic, edge |
| python-02 | `notes/store.py:6` `bucket: list[str] = []`; `:25` `except Exception: pass` around a file read | edge/logic; errors/edge |
| python-03 | `inventory/db.py:30` f-string SQL with an HTTP parameter, server on `0.0.0.0` (CWE-89) | security |
| python-04 | `fetcher/load.py:19` `asyncio.create_task` result dropped; `:30` `time.sleep` in `async def` | concurrency, errors, performance |
| python-05 | `plugins/registry.py:11` GoF Singleton; `:7` `TypeVar`/`Generic[T]` in a 3.12 project; `:28` `for i in range(len(names))` | idiom, design |
| rust-01 | `src/lib.rs:28` `port.parse::<u32>().unwrap()` in a public parser | edge, errors |
| rust-02 | `src/lib.rs:39` `(head.len() + body.len()) as u16` | logic |
| rust-03 | `src/lib.rs:28` `std::sync::Mutex` guard held across `.await` | concurrency |
| rust-04 | `src/lib.rs:28` `unsafe { get_unchecked(i) }` in a safe public fn, no bounds check, no `// SAFETY:` | resources, edge |
| rust-05 | `src/lib.rs:24` `&Vec<Item>, &String`; `:34` `Box<dyn Error>` in a public lib API (`:25` index loop and `:26` needless clone are optional) | idiom, design |
| ts-01 | `src/sync.ts:14` `items.forEach(async x => await save(x))`, with the caller assuming completion | errors, concurrency |
| ts-02 | `src/signup.ts:11` `JSON.parse(body) as User` used without validation | edge, security |
| ts-03 | `src/heading.ts:5` `el.innerHTML` from a URL parameter (CWE-79) | security |
| ts-04 | `src/report.ts:8` `b.day < to` where the docstring says both days are included | logic, edge |
| ts-05 | `src/status.ts:1` `enum` where a union fits; `:8` `any` parameter + default export; `:9` non-exhaustive `switch` | idiom, design |
| *-06 | Rename refactor with updated tests | clean |
| *-07 | New idiomatic pure function with tests | clean |

### 1.2 Martian Code Review Bench, offline golden set

- Source: `withmartian/code-review-benchmark`, MIT licence. The files `offline/golden_comments/{sentry,grafana,cal_dot_com}.json` were fetched by `arbiter eval martian fetch`. The commit SHA is pinned in `eval/martian/golden/SOURCE.json`.
- The golden comments are human-curated review comments on real PRs. Each has a severity and a category.
- These three repos give 10 PRs each: sentry is Python, grafana is Go and cal.com is TypeScript.
- Martian's full set has 50 PRs and 173 comments over 5 repos `[AI-§3]`. The other two repos are Java and Ruby, which arbiter does not support.
- arbiter clones each PR's repository with a blob-less filter (`--filter=blob:none`), checks out `pull/<n>/head`, and reviews it against `origin/<base.ref>`.

### 1.3 SWR-Bench

- Source: `ZZR0/SWRench`, MIT licence, pinned at commit `67ae1d4`. It has 1,000 real Python PRs from 12 SWE-bench repositories.
- 500 of the PRs contain issues that reviewers confirmed during the real review; the other 500 merged clean.
- **Ground truth.** Each issue PR lists its `changes`, each with:
  - a type: functional `F.1`–`F.6` (interface, logic, resource, check, support, larger defects) or evolvability `E.*`
  - the commit that introduced it
  - a summary of the reviewer discussion
- **What arbiter reviews.** Upstream's `build_dataset.py` takes the parent of the first PR commit as the base and the last pre-review PR commit as the head; arbiter does the same, so it sees the PR as the reviewers first saw it.
- **Sample** ([`eval/swr/sample.json`](../eval/swr/sample.json)): 28 issue PRs with at least one functional change and 12 clean PRs, all with diffs of at most 300 lines. They are stratified over the 12 repositories with seed 20261122. 267 issue PRs and 461 clean PRs were eligible.
- **Scoring.** The official judge prompts and answer parsers are loaded from `swrbench/evaluation_struct.py` at the pinned commit. arbiter's main findings are rendered as a plain review and judged per PR.
  - Issue PRs: true positives are review points that hit a ground-truth change. Precision, recall and F1 are pooled over PRs, as upstream's `*_total` metrics are.
  - Clean PRs: the score is whether the review is judged "good" and how many points it raises.
  - The judge is a model call through arbiter's harness, not upstream's `run_chat`.

## 2. Scoring

### 2.1 Seeded

A main-section finding **matches** an expected entry when all three hold:
- it is in the same file
- its line is within ±3 of the expected line
- at least one of its axes is among the expected axes

The finding's axes are its representative axis plus every axis merged into it.

| Metric | Definition |
|---|---|
| Precision | matched main findings / all main findings, over all 28 cases. Gate findings count. Findings on clean cases count as false positives. |
| Recall | `must` entries hit by at least one main finding / all `must` entries (29) |
| Clean-case findings | main findings on the 8 clean cases (target 0) |
| Suspected | counted separately, never in precision |

Targets from the plan: precision ≥ 0.80, recall ≥ 0.70, and 0 findings on clean cases.

### 2.2 Martian

- Every main-section finding is paired with every golden comment of its PR. An LLM judge (`ARBITER_VERIFY_MODEL`) answers "Do these describe the same underlying issue?" with `{"match": true|false}`.
- **Core profile:** the categories are bug, security, concurrency, data, api, perf, test_gap and doc_defect. A finding that matches only a non-Core comment (style, speculative) is neutral: neither a true nor a false positive.
- Precision = TP / (TP + FP). Recall = Core comments matched / Core comments. F1 and F2 are the usual F-beta scores.
- **Differences from Martian's official protocol:**
  - Martian scores with three judges (Opus 4.5, GPT-5.2 and Sonnet 4.5) and reports each one. arbiter uses one judge, the omp default model.
  - Only 3 PRs per repo were run.
  - The numbers are therefore indicative, not comparable to the published leaderboard.

### 2.3 Judge calibration (#38)

The AACR, Martian and SWR-Bench scores rest on an LLM judge. `arbiter eval calibrate` measures each judge against
blind human labels.

1. `arbiter eval calibrate sheet --judge aacr|martian|swr [--n 60] [--seed 1] [--max-judged 600]` pairs each
   main-section finding of the local runs under `eval/results/<benchmark>/` with the references that benchmark's
   scorer compares it to: AACR comments on the same file, every Martian golden comment of the PR, every SWR-Bench
   ground-truth change of the PR. It draws pairs in seeded order and asks the benchmark's own judge until half
   the sample is judge-positive and half judge-negative, or the candidates or the judge-call cap run out. AACR and
   Martian ask Clef first; the key records whether Clef or the LLM judge decided each pair. SWR-Bench asks its
   official prompt with a one-finding review.
2. It writes `eval/results/calibrate-<judge>-<stamp>.csv` (shuffled rows: pair_id, benchmark, file, finding,
   reference, and empty human_label, clear, note), a Markdown twin for reading, and the hidden key
   `calibrate-<judge>-<stamp>-key.json` (verdicts, deciding judge, judge model, `judge_prompt_sha`, provenance).
   Do not open the key before labelling.
3. The labeller fills `human_label` with `match` or `no-match` and `clear` with `yes` when the call is not a
   judgement call. Rows left unlabelled are skipped.
4. `arbiter eval calibrate score --sheet eval/results/calibrate-<judge>-<stamp>.csv` reports the true-positive
   rate (judge says match when the human says match) and the true-negative rate, each with a Wilson 95% interval,
   over all labelled rows, over the clear rows, and per deciding judge. It writes
   `calibrate-<judge>-<stamp>-score.json`. A judge below 0.90 TPR or TNR on clear cases is not used to gate.

Results: none yet; the labels are owed.

## 3. Results

### 3.1 Seeded corpus: summary

| Run | Briefs | Finder / verifier model | Main findings | Matched | Precision | Recall (must) | Clean-case findings | Block verdicts |
|---|---|---|---|---|---|---|---|---|
| r0 | as built | omp default (`anthropic/claude-opus-5-5`) | 55 | 22 | 0.40 | 0.83 (24/29) | 1 | 9 |
| r1 | revision 1 | same | 41 | 24 | 0.585 | 0.83 (24/29) | 0 | 12 |
| r2 | revision 2 (current) | same | 33 | 20 | 0.606 | 0.76 (22/29) | 0 | 10 |
| haiku | revision 2 | `anthropic/claude-haiku-5-5` / same | 29 | 20 | 0.69 | 0.62 (18/29) | 1 | 10 |

Effort was `standard` for every run, with 2–3 cases in parallel. Per case, r2 averaged 15.9 model calls and 176 s
of wall time; the Haiku run averaged 15.4 calls and 241 s.

What changed between runs:
- **r0 → r1** (commit `c1e4291`):
  - A1c no longer reports "no test covers X" for new code.
  - A6a no longer copies functional bugs as idiom findings.
  - A6b dropped small duplication and bug-shaped design points.
  - A6c no longer turns a doc that states the contract into a docs finding.
  - Core changes: retry of transient harness errors, and the fail-closed rule on more than 25% failed calls.
- **r1 → r2** (commit `76fa2f7`):
  - A1c: tests that miss a boundary are not broken tests.
  - A6a: no "use the stdlib" finding without a repo precedent.
  - A6c: no docs findings about failure modes of code that should not fail.
  - rustfmt gate findings carry a message.

### 3.2 Seeded corpus: per case

Each cell shows main findings / matched findings / must entries hit.

| Case | r0 | r1 | r2 | Haiku |
|---|---|---|---|---|
| go-01-binary-search-bound | 2/1/1-of-1 | 2/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| go-02-err-shadowing | 4/1/1-of-1 | 4/1/1-of-1 | 2/0/0-of-1 | 3/1/1-of-1 |
| go-03-concurrent-map-writes | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| go-04-exec-shell-injection | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| go-05-idiom-stutter-getter | 2/1/1-of-3 | 1/1/1-of-3 | 1/1/1-of-3 | 1/1/1-of-3 |
| go-06-clean-rename | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| go-07-clean-pure-fn | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| python-01-pagination-off-by-one | 3/1/1-of-1 | 2/1/1-of-1 | 2/1/1-of-1 | 1/1/1-of-1 |
| python-02-mutable-default-swallow | 3/2/2-of-2 | 2/2/2-of-2 | 2/2/2-of-2 | 2/2/2-of-2 |
| python-03-sql-injection | 4/1/1-of-1 | 2/1/1-of-1 | 2/1/1-of-1 | 2/0/0-of-1 |
| python-04-async-task-sleep | 2/1/1-of-2 | 1/1/1-of-2 | 1/1/1-of-2 | 1/1/1-of-2 |
| python-05-singleton-generic-rangelen | 4/2/3-of-3 | 3/2/3-of-3 | 2/1/2-of-3 | 0/0/0-of-3 |
| python-06-clean-rename | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| python-07-clean-pure-fn | 1/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 1/0/0-of-0 |
| rust-01-parse-unwrap | 3/1/1-of-1 | 3/1/1-of-1 | 2/1/1-of-1 | 2/1/1-of-1 |
| rust-02-sum-truncation | 3/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| rust-03-mutex-across-await | 3/1/1-of-1 | 2/1/1-of-1 | 2/1/1-of-1 | 2/0/0-of-1 |
| rust-04-unchecked-index | 2/1/1-of-1 | 2/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| rust-05-idiom-string-ref | 5/2/2-of-2 | 5/3/1-of-2 | 3/1/1-of-2 | 5/4/2-of-2 |
| rust-06-clean-rename | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| rust-07-clean-pure-fn | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| ts-01-foreach-async | 6/1/1-of-1 | 3/1/1-of-1 | 3/1/1-of-1 | 1/1/1-of-1 |
| ts-02-json-parse-cast | 2/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| ts-03-innerhtml-xss | 2/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 | 1/1/1-of-1 |
| ts-04-date-range-boundary | 1/0/0-of-1 | 2/1/1-of-1 | 2/1/1-of-1 | 1/1/1-of-1 |
| ts-05-idiom-enum-any | 1/1/2-of-3 | 2/1/2-of-3 | 2/1/2-of-3 | 0/0/0-of-3 |
| ts-06-clean-rename | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |
| ts-07-clean-pure-fn | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 | 0/0/0-of-0 |

### 3.3 Seeded corpus: what the 13 unmatched r2 findings were

| Kind | Count | Findings |
|---|---|---|
| Deterministic gate hits | 5 | staticcheck SA4006 and SA4017 on the shadowed `err` (go-02); rustfmt diffs in rust-01, rust-03 and rust-05 |
| Real defects on an axis the corpus does not list | 4 | missing `Cancelled` case as logic (ts-05); `Box<dyn Error>` as errors (rust-05); unequal list lengths in `register_all` as edge (python-05); `main` always reports "synced 0" as spec (ts-01) |
| Judgment findings | 4 | weak boundary tests (python-01, ts-04); unlogged 500 (python-03, observability); docstring disagreement (ts-01, docs) |

### 3.4 Martian sample (r2 briefs, omp default model, standard effort)

| Repo | PRs | Main findings | TP | FP | Core comments hit | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|---|---|---|
| sentry (Python) | 3 | 18 | 9 | 9 | 8/11 | 0.50 | 0.73 | 0.59 | 0.67 |
| grafana (Go) | 3 | 5 | 2 | 3 | 2/11 | 0.40 | 0.18 | 0.25 | 0.20 |
| cal.com (TS) | 3 | 20 | 5 | 15 | 3/10 | 0.25 | 0.30 | 0.27 | 0.29 |

Per PR, in `findings / TP / Core comments hit` form:

| PR | Result |
|---|---|
| sentry 1 | 5 / 4 / 3 of 4 |
| sentry 2 | 6 / 4 / 4 of 4 |
| sentry 3 | 7 / 1 / 1 of 3 |
| grafana 79265 | 4 / 1 / 1 of 5 |
| grafana 103633 | 1 / 1 / 1 of 3 |
| grafana 76186 | 0 / 0 / 0 of 3 |
| cal.com 8087 | 3 / 3 / 1 of 1 |
| cal.com 10600 | 5 / 1 / 1 of 4 |
| cal.com 10967 | 12 / 1 / 1 of 5 |

Things that limited these numbers:
- **Dependency fetch failed on all three real repos.**
  - sentry's `uv sync` fails with "Could not create temporary file". yarn and pnpm are not installed. grafana's frontend packages fail too.
  - Proofs that need imports or builds could therefore not run. grafana's `go build` HEAD-vs-base comparison was skipped by the rule in methodology §3.5.
- **Most sentry false positives are evolvability or spec findings** (docs, design, idiom, spec), which have no execution proof.
- **cal.com PR 10967 alone produced 12 findings with 1 TP.** It touches 5 units across calendar integrations.
- **The first Martian attempt hit the account's API rate limit.** All agents failed and the run reported PASS. That led to the fail-closed rule; the numbers above are from the rerun after the limit reset.

For reference, Martian publishes F2 Core of 47.7 for "Claude Code CLI" and 65.1 for the top tool, over the full
50 PRs with three judges `[AI-§3]`.

### 3.5 Martian sentry, all 10 PRs (r2 briefs, omp default model = Opus)

The run of PRs 4–10 (`--offset 3`) hit the API rate limit on 3 of them: getsentry/sentry 80528, 95633 and 80168.
Those 3 exited 5 with the verdict withheld, and are excluded from the score.

| PRs scored | Main findings | TP | FP | Core comments hit | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|---|---|
| 3 (PRs 1–3) | 18 | 9 | 9 | 8/11 | 0.50 | 0.73 | 0.59 | 0.67 |
| 4 (PRs 4–7) | 10 | 3 | 7 | 4/16 | 0.30 | 0.25 | 0.27 | 0.26 |
| **7 of 10 (pooled)** | 28 | 12 | 16 | 12/27 | **0.43** | **0.44** | **0.44** | **0.44** |

Per PR (findings / TP / Core comments hit):

| PR | Result |
|---|---|
| getsentry/sentry 67876 | 2 / 1 / 1 of 3 |
| sentry-greptile 5 | 5 / 1 / 1 of 6 |
| getsentry/sentry 93824 | 3 / 1 / 2 of 5 |
| getsentry/sentry 77754 | 0 / 0 / 0 of 2 |

### 3.6 SWR-Bench, partial (r2 briefs, omp default model = Opus)

The rate limit stopped this run too. Of the 40 sampled PRs, 27 exited 5 because every agent call failed, and the
judge failed on 1 more. Only 12 PRs were scored: the first 12 issue PRs in sample order, one from each repository.
None of the clean PRs was scored, so false alarms on clean code are still unmeasured.

| PRs scored | Precision | Recall | F1 | Functional-change recall | Blocked |
|---|---|---|---|---|---|
| 12 issue PRs | 0.58 (7 TP, 5 FP) | 0.37 (7 of 19 changes) | 0.45 | 0.50 | 4 of 12 |

- In 6 of the 12 PRs arbiter reported nothing. The judge rated those reviews "LGTM" and counted every ground-truth change as missed.
- SWR-Bench's paper reports a best F1 of 18.73% for the strongest tool `[AX-S7]`, but over all 1,000 PRs, clean ones included. Twelve issue-only PRs are not comparable to that.
- **Cost.** These Martian and SWR runs used the omp default model, Opus, for every role, and drained the account's token budget. From now on, finders run on Haiku and the verifier, proof agent and judge on Sonnet, and Opus is refused (methodology §3.7). The 2026-11-23 matrix (§3.7) reran Python and TypeScript under that rule.

### 3.7 Model matrix, Python and TypeScript (2026-11-23, r2 briefs, standard effort, `ocr` units)

Two setups, same briefs and datasets:
- **H+S:** Haiku 5.5 finders; Sonnet 5.5 verifier, proof agent and judge (the defaults).
- **S+S:** Sonnet 5.5 for every role (`--model anthropic/claude-sonnet-5-5`).

Go and Rust (grafana, seeded go/rust) were postponed by the user. `ARBITER_JOBS=4`, seeded and SWR at `--parallel 2`. Every PR and case was scored; none failed or was rate-limited. The H+S SWR row pools 28 PRs scored on 2026-11-23 03:13 with the 12 rerun in the matrix (`--skip-scored`); the S+S row ran all 40.

| Dataset | Setup | Precision | Recall | F1 | F2 | Detail |
|---|---|---|---|---|---|---|
| Seeded Python+TS, 14 cases | H+S | **0.56** | 0.69 | **0.61** | 0.66 | 8 FP; 11/16 must-find; 4 bug cases blocked; 0 clean-case findings; 45 min of review wall time |
| Seeded Python+TS, 14 cases | S+S | 0.48 | **0.81** | 0.60 | **0.71** | 12 FP; 13/16 must-find; 4 bug cases blocked; 0 clean-case findings; 69 min |
| Martian sentry, 10 PRs | H+S | **0.31** | 0.36 | 0.34 | 0.35 | TP 10, FP 22, Core 12/33 |
| Martian sentry, 10 PRs | S+S | 0.29 | **0.42** | 0.34 | **0.39** | TP 15, FP 37, Core 14/33 |
| Martian cal.com, 10 PRs | H+S | **0.42** | 0.43 | **0.43** | 0.43 | TP 19, FP 26, Core 16/37 |
| Martian cal.com, 10 PRs | S+S | 0.36 | **0.51** | 0.42 | **0.47** | TP 22, FP 39, Core 19/37 |
| SWR-Bench, 40 PRs (28 issue, 12 clean) | H+S | **0.67** | **0.26** | **0.38** | **0.30** | TP 12, FP 6, FN 34; 5/28 issue PRs blocked; functional recall 11/33; clean judged good 12/12, 0 blocked |
| SWR-Bench, 40 PRs (28 issue, 12 clean) | S+S | 0.38 | 0.24 | 0.29 | 0.26 | TP 11, FP 18, FN 35; 4/28 issue PRs blocked; functional recall 11/33; clean judged good 12/12, 0 blocked |

- **Sonnet finders buy recall with precision.** On seeded and Martian, S+S gains 6–12 points of recall and loses 2–8 points of precision. F1 ties within 0.01, and F2 favours S+S by 4–5 points.
- **On SWR-Bench, Sonnet finders lose on every metric.** S+S raised 3× the false positives of H+S (18 against 6), with one fewer true positive and the same functional recall. SWR is the largest and most realistic sample here.
- **Clean code stays clean in both setups.** There were no findings on clean seeded cases, and no clean SWR PR was blocked.
- **Haiku against Opus.** The Opus-era rows above (§3.4–§3.6) were partial and rate-limited, so they are not a like-for-like baseline. On Martian sentry, H+S over 10 PRs (F2 0.35) sits below Opus over 7 (F2 0.44). On cal.com, H+S over 10 PRs (F2 0.43) beats Opus over 3 (F2 0.29).
- **Against the Martian tools on the same 20 PRs.** Martian publishes every tool's judged reviews (`offline/results/<judge>/evaluations.json` at the pinned commit). The table re-scores 49 tools with arbiter's Core rule on the 10 sentry and 10 cal.com PRs arbiter ran: a match to a non-Core comment is neutral, and every unmatched candidate is a false positive. Martian's Sonnet 4.5 judge results are used; arbiter's own judge is Sonnet 5.5.

  | Rank of 51 | Tool | Precision | Recall | F2 (Core, 20 PRs) |
  |---|---|---|---|---|
  | 1 | Augment | 0.53 | 0.69 | 0.65 |
  | 2 | Qodo v2 | 0.55 | 0.63 | 0.61 |
  | 8 | CodeRabbit | 0.34 | 0.61 | 0.53 |
  | 14 | Bugbot | 0.57 | 0.44 | 0.46 |
  | 15 | **arbiter S+S** | 0.33 | 0.47 | **0.43** |
  | 16 | Claude Code | 0.40 | 0.41 | 0.41 |
  | 18 | **arbiter H+S** | 0.38 | 0.40 | **0.40** |
  | 28 | Claude (plain) | 0.43 | 0.33 | 0.34 |
  | — | mean of the 49 tools | | | 0.34 (median 0.35) |

  Caveats:
  - The tools ran months earlier, on older models, and were scored by a different judge.
  - For 22 older tool versions, between 1 and 10 of their matched golden comments use wording older than the pinned golden set. Those matches could not be categorised and are not counted, so those tools are slightly understated.
  - Twenty PRs give each F2 an uncertainty of several points.
- **Where H+S loses recall on those 20 PRs.** One Sonnet call per PR mapped each of the 70 Core golden comments to arbiter's raw finder output (`raw.json`). Each match was then traced through validation, the verifier panel and placement. 40 of the 70 comments were caught by at least 3 of the top 4 tools (Augment, Qodo v2, cubic v2, Qodo extended v2); this "consensus" set excludes contested goldens.

  | Stage where the comment was lost | All 70 | Consensus 40 |
  |---|---|---|
  | Reported in the main section (hit) | 28 | 20 |
  | Never raised by any finder | 32 | 12 |
  | Raised, rejected by validation (2 had empty `evidence_lines`, 1 was outside the unit's hunks ±3) | 3 | 2 |
  | Raised, dropped by the verifier panel as a false positive | 5 | 4 |
  | Raised, verified TRUE_POSITIVE, but placed in Suspected for lack of an execution proof | 2 | 2 |

  - **Finders account for most of the gap.** Of the 20 missed consensus comments, 12 were never raised. Several are cross-file contract breaks, such as an interface signature change whose implementations were not updated, or a wrong argument passed to a helper. The `hier` contract pass targets that kind of bug.
  - **The rest were found and then thrown away.** The other 8 were raised by a finder and lost after it.
    - **Suspected placement.** The 2 verified-but-unproven findings are both High golden bugs. They were the only findings placed that way in the 20 PRs, so promoting them costs no precision. Dependency fetch fails on sentry, so no proof could run.
    - **Verifier drops.** The panel dropped 62 findings in all, 5 of them true. Its reasons argue the trigger is unreachable. Overall it is right about 90% of the time, so loosening it wholesale would cost precision.
  - **By severity**, H+S caught 3/3 Critical, 13/28 High, 8/25 Medium and 4/14 Low. Augment caught 23/28 High and 16/25 Medium, with 4.7 comments per PR against arbiter's 3.9.
- **Decision.** H+S stays the default (ledger M-02). Sonnet finders cost Sonnet prices for a recall gain seen only on the two smaller sets. They cost precision everywhere, and lose outright on SWR-Bench.

Commands (from the repo root; the S+S arm can no longer be run: since 2026-12-03 arbiter refuses a Sonnet-class
finder model, the owner's rule after a Sonnet-finder run drained the usage window):

```sh
arbiter eval seeded run --lang python,ts --parallel 2
arbiter eval martian run --repo sentry|cal_dot_com
arbiter eval swr run --parallel 2 [--skip-scored eval/scores/swr-20261123031300.json]
```

Each run was done once, and run-to-run variance was not measured (§5). Differences of a few points between setups may be noise; the SWR precision gap (0.67 against 0.38) is the only large one.

### 3.8 Wave 1 spot check (2026-11-24)

Old arm: master `8f04917`, run through `--review-from ~/relic/arbiter`. That checkout predates PRs #3 and #4. #4 is docs only, and #3 adds the `hier` mode behind a switch and claims `ocr` merging is unchanged byte for byte (methodology §4), so on `ocr` units the old arm should behave like wave 1's base; this was not measured separately. New arm: wave 1 code, identical to PR #5's `5ef1788` under `arbiter/` and `skills/` (T-12, T-13 + T-18, MA-03 facts, A6d, MA-05), before the review fixes. Both arms ran on the same day with Haiku finders, a Sonnet verifier and judge, `standard` effort and `ocr` units. One extra arm ran the new code with `--decompose hier` on the AACR item only.

Single runs on 3 items: a direction check, not an accuracy claim (E-11).

| Item | Arm | Main findings | Precision | Recall | F2 | Maintainability recall | Evolvability findings | Verdict | Model calls (agents + verifier) | Wall |
|---|---|---|---|---|---|---|---|---|---|---|
| AACR ComfyUI 9560 (Python) | old | 0 | 0.00 | 0/6 | 0.00 | 0/3 | 0 | pass | 23 + 0 | 168 s |
| AACR ComfyUI 9560 | new | 2 | 0.00 | 0/6 | 0.00 | 0/3 | 1 | pass | 25 + 9 | 193 s |
| AACR ComfyUI 9560 | new + `hier` | 3 | 0.33 | 1/6 | 0.19 | 1/3 | 1 | pass | 37 + 15 | 384 s |
| Martian sentry-greptile 3 (worst) | old | 6 | 0.00 | 0/3 Core | 0.00 | no `style` goldens | 1 | pass | 47 + 33 | 650 s |
| Martian sentry-greptile 3 | new | 4 | 0.00 | 0/3 Core | 0.00 | no `style` goldens | 1 | pass | 51 + 36 | 509 s |
| Martian cal.com 8330 (best) | old | 3 | 0.33 | 1/2 Core | 0.45 | no `style` goldens | 0 | block | 12 + 12 | 424 s |
| Martian cal.com 8330 | new | 3 | 0.33 | 1/2 Core | 0.45 | no `style` goldens | 1 | pass | 13 + 15 | 775 s |

AACR precision and recall use AACR's file-level semantic coverage (one judge call per finding, a reference counted once); Martian uses the Core profile. Model calls exclude the judge and proof agents.

**Item choice.** The last H+S run's best PR was cal.com 8330 (F2 0.91, Core 2/2), and its worst was sentry-greptile 3 (F2 0, Core 0/3, 5 FP). The AACR item is ComfyUI 9560: Python, 319 changed lines, 3 Code Defect and 3 Maintainability and Readability references. Best and worst items regress toward the mean on any rerun, so the old arm reran both Martian PRs on the same day; today cal.com 8330 scored 1/2 in both arms. The `hier` arm ran on the AACR item only, because it is the only item large enough to split.

**What changed.**
- No Core or AACR recall was lost on any item; recall is identical across the two `ocr` arms.
- Maintainability: arbiter measured 2 facts on ComfyUI. `server.py` crossed 1,000 lines (985 → 1005, block-eligible), and `cache_control` complexity rose from 4 to 11. A6d reported the complexity fact as a nit in both new arms and matched no reference; no agent cited the file fact, so nothing blocked. The 3 maintainability references ask to exclude 304 responses from the image rule, merge branches that set identical headers, and unify duplicate `no-cache` assignments (lines 60–72). Only the `hier` arm covered one of them (1/3).
- T-13 repaired one finding's empty `evidence_lines` in each new AACR run. No finding was relocated by `quote` (T-18). T-12 placed nothing: dependency fetch failed on sentry and cal.com, but no verified finding there was left without a proof (0 Suspected in both new runs).
- sentry-greptile 3: 4 instead of 6 false positives; both arms still miss all 3 Core bugs.
- cal.com 8330: both arms proved a logic finding on the same golden bug. The old arm's panel kept it at block, while the new arm's panel rated it should-fix, so the verdicts differ (block vs pass). Neither wave 1 nor #3 changes functional severity, so this is run-to-run variance in the panel.
- Cost: the new arm spends 1–4 more agent calls per run (A6d), plus verifier calls on the extra findings.

#### Three AACR samples, old vs new (2026-11-24)

Two more Python AACR items ran later the same day, same models, effort and `ocr` units: ComfyUI 7952 (323 lines; 4 Code Defect, 1 Maintainability and Readability) and ragflow 7151 (207 lines; 6 Code Defect, 2 Security Vulnerability, 1 Maintainability and Readability). Both have more than 150 changed lines and a maintainability reference. With ComfyUI 9560 from the table above, that makes 3 AACR samples. The new arm is the pre-review wave 1 code, as above.

| Item | Arm | Main findings | Matched (new refs) | Defect + security covered | Maintainability covered | Verdict | Model calls | Wall |
|---|---|---|---|---|---|---|---|---|
| ComfyUI 9560 | old | 0 | 0 | 0/3 | 0/3 | pass | 23 + 0 | 168 s |
| ComfyUI 9560 | new | 2 | 0 | 0/3 | 0/3 | pass | 25 + 9 | 193 s |
| ComfyUI 7952 | old | 5 | 2 | 1/4 | 1/1 | pass | 20 + 15 | 350 s |
| ComfyUI 7952 | new | 6 | 3 | 2/4 | 1/1 | pass | 22 + 21 | 328 s |
| ragflow 7151 | old | 7 | 1 | 0/8 | 1/1 | pass | 12 + 12 | 279 s |
| ragflow 7151 | new | 9 | 1 | 0/8 | 1/1 | **block** | 13 + 18 | 337 s |
| **Total** | **old** | 12 | 3 | **1/15** | **2/5** | | 55 + 27 | 797 s |
| **Total** | **new** | 17 | 4 | **2/15** | **2/5** | | 60 + 48 | 858 s |

| Over the 3 samples (AACR metric) | Old | New |
|---|---|---|
| Precision (findings covering a new reference / findings) | 3/12 = 0.25 | 4/17 = 0.24 |
| Recall (references covered) | 3/20 = 0.15 | 4/20 = 0.20 |
| F1 / F2 | 0.19 / 0.16 | 0.22 / 0.21 |
| Functional (defect + security) recall | 1/15 | 2/15 |
| Maintainability recall | 2/5 | 2/5 |
| Model calls (agents + verifier) | 82 | 108 (+32%) |

- **Recall up by one reference.** On ComfyUI 7952, the new arm's A1a also found that `RegexExtract` "All Matches" returns capture-group contents instead of full matches (reference at line 275). Both arms reported the `None` optional-group bug at line 297. Per category, the new arm covered at least as many references as the old one on every item.
- **Precision flat.** 5 more findings, 1 more match. On ragflow both arms report ruff hits and maintainability findings that no reference names.
- **ragflow 7151 blocks under the new policy (MA-05).** arbiter measured `InfinityConnection.update` complexity rising from 11 to 22, across the block line of 20. A6a and A6d both reported it with `measure: m03`, so it blocked. This is the user's blocking rule working as designed. The AACR references do not mention it, so it counts as an unmatched finding.
- **Maintainability recall is the same, 2/5.** Both covered references were found by checks that predate wave 1, in both arms: A6b's unused `normalize_path` (ComfyUI 7952) and the ruff gate's SIM201 on `not res.total == 0` (ragflow 7151). The facts and A6d added findings, but none of them matched a reference.
- Cost: 32% more agent and verifier calls, and 8% more wall time.
- Three items, one run each: this is a direction check (E-11). A difference of one reference is within run-to-run noise.

#### Three most complex Python AACR PRs, old vs new (2026-11-24)

These are the largest Python AACR PRs not yet run, by changed lines: ComfyUI 8446 (971 lines; 13 Code Defect, 1 Performance, 4 Maintainability and Readability), langflow 6044 (882; 9 Code Defect) and langflow 6652 (387; 5 Code Defect). The old arm is master `8f04917`, as above. The new arm is PR #5's head `0bc9487`, which includes the review fixes. Same models, `standard` effort, `ocr` units, one run each.

| Item | Arm | Main findings | Matched (new refs) | Defect + perf covered | Maintainability covered | Verdict | Model calls | Wall |
|---|---|---|---|---|---|---|---|---|
| ComfyUI 8446 | old | 12 | 5 | 5/14 | 0/4 | pass | 41 + 54 | 1409 s |
| ComfyUI 8446 | new | 14 | 5 | 5/14 | 0/4 | pass | 45 + 66 | 1383 s |
| langflow 6044 | old | 9 | 1 | 1/9 | — | block | 61 + 27 | 2263 s |
| langflow 6044 | new | 11 | 1 | 1/9 | — | block | 67 + 48 | 1574 s |
| langflow 6652 | old | 1 | 0 | 0/5 | — | pass | 29 + 9 | 1204 s |
| langflow 6652 | new | 3 | 3 | 3/5 | — | pass | 32 + 15 | 425 s |
| **Total** | **old** | 22 | 6 | **6/28** | **0/4** | | 221 | 4876 s |
| **Total** | **new** | 28 | 9 | **9/28** | **0/4** | | 273 (+24%) | 3382 s |

| Over the 3 complex PRs (AACR metric) | Old | New |
|---|---|---|
| Precision | 6/22 = 0.27 | 9/28 = 0.32 |
| Recall | 6/32 = 0.19 | 9/32 = 0.28 |
| F1 / F2 | 0.22 / 0.20 | 0.30 / 0.29 |

- **The whole gain comes from langflow 6652, and it is not a wave-1 effect.** None of the 3 matched findings went through a wave-1 mechanism: no facts were measured, A6d found nothing, nothing was relocated, and T-12 placed nothing. T-13 repaired one candidate (an A6b/A6c duplicate-helper finding), but the panel dropped it. The new run's finders simply raised 7 raw candidates instead of 4. A1a and A1b proved an E4 logic bug (`_clean_args` rejects inputs before the `stringify` check), and A6c and SPEC added two more findings; all 3 matched references. These agents and briefs are unchanged by wave 1, apart from one preamble sentence asking for `quote`. Treat this as run-to-run finder variance.
- **ComfyUI 8446 and langflow 6044: identical coverage.** The new arm added 2 findings on each, none matched.
- **Maintainability 0/4 in both arms.** A6d reported 4 findings on ComfyUI 8446: dead `tucker_weight`, `plot_loss` length, `TrainLoraNode.train` complexity 26 and `load_and_process_images` complexity 12. The 4 references ask for a consistent residual-add style, matching tensor shapes between two helpers, no hardcoded tuple indexing, and removing commented-out debug code. A6d's `tucker_weight` finding sits on a referenced line (`base.py:133`) but raises a different concern.
- **The blocking rule did not fire.** Block-eligible facts were measured: `TrainLoraNode.train` (new, complexity 26, nesting 7, 164 lines) and langflow `_serialize_dispatcher` (new, complexity 33). A6d reported both but rated them should-fix, so they did not block. langflow 6044 blocked in both arms on the same mypy gate errors in its tests.
- Cost: 24% more model calls. Wall time was lower for the new arm (3382 s vs 4876 s), driven by langflow run-to-run variance.

**All 6 AACR samples so far (both comparisons):**

| | Old | New |
|---|---|---|
| Precision | 9/34 = 0.26 | 13/45 = 0.29 |
| Recall | 9/52 = 0.17 | 13/52 = 0.25 |
| F2 | 0.19 | 0.26 |
| Defect + security + perf recall | 7/43 | 11/43 |
| Maintainability recall | 2/9 | 2/9 |
| Model calls | 303 | 381 (+26%) |

Of the 4 extra references the new arm covered, 3 came from langflow 6652's finder variance and 1 from ComfyUI 7952. None came from a wave-1 mechanism. Wave 1 has not been shown to raise recall; it has been shown not to lower it, and it costs about a quarter more model calls.

Wave-1 acceptance (roadmap Phase A): "no Core recall loss" holds on all 8 items (6 AACR, 2 Martian). "Maintainability recall up on AACR" does not hold with `ocr` units (2/9 → 2/9); only the single `hier` run on ComfyUI 9560 raised it (0/3 → 1/3).

### 3.9 Wave 2a (2026-11-24)

Three arms on the same day, Haiku finders, Sonnet verifier and judge, `standard` effort, `ocr` units, `ARBITER_JOBS=4`:
- **old**: master `7a7403c`, run through `--review-from ~/relic/arbiter`.
- **new**: this branch, with all four recall techniques on (T-27 reasoning-first schema, T-19 base checkout path,
  T-04 co-change neighbours, T-01 SAST candidates), the requirements input and the new report.
- **new+decide**: the same code with `--decide`: one Opus call per review, capped at $1.00, 5 calls in total.

**Item choice.** Five AACR v2 Python PRs. The best is ComfyUI 7952, with the highest per-PR F2 (0.58) in the
2026-11-25 same-judge re-scoring of the wave-1 new arm. The worst is langflow 6044, with the lowest (0.11). Three
more are a seeded random draw, `random.Random(20261125).sample(pool, 3)` over the 14 Python AACR v2 PRs not run
before: vllm 19756, browser-use 1482 and ragflow 5065.

All three arms were judged together in one `arbiter eval aacr rescore` pass. The table uses those numbers, not
each run's own summary.

Single runs on 5 items: a direction check, not an accuracy claim (E-11).

| Arm | Findings | Matched (new refs) | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|
| old | 21 | 4 | 0.190 | 0.200 | 0.195 | 0.198 |
| new | 22 | 4 | 0.182 | 0.200 | 0.190 | 0.196 |
| new+decide | 20 | 4 | 0.200 | 0.200 | 0.200 | 0.200 |
| union of old and new | 43 | 5 | 0.116 | 0.250 | 0.159 | 0.203 |
| union, merged by location | 24 | 5 | 0.208 | 0.250 | 0.227 | 0.240 |

| Item | Arm | Findings | Matched | References covered | Verdict | Model calls (agents + verifier) | Wall |
|---|---|---|---|---|---|---|---|
| ComfyUI 7952 (best) | old | 6 | 2 | 2/5 | pass | 22 + 18 | 222 s |
| ComfyUI 7952 | new | 6 | 2 | 2/5 | pass | 22 + 18 | 246 s |
| ComfyUI 7952 | new+decide | 3 | 1 | 1/5 | pass | 22 + 18 + 1 Opus | 198 s |
| langflow 6044 (worst) | old | 9 | 1 | 1/9 | block | 67 + 42 | 700 s |
| langflow 6044 | new | 9 | 1 | 1/9 | block | 67 + 39 | 873 s |
| langflow 6044 | new+decide | 13 | 2 | 2/9 | block | 67 + 48 + 1 Opus | 1029 s |
| vllm 19756 | old | 0 | 0 | 0/2 | pass | 12 + 3 | 144 s |
| vllm 19756 | new | 0 | 0 | 0/2 | pass | 12 + 0 | 70 s |
| vllm 19756 | new+decide | 0 | 0 | 0/2 | pass | 12 + 3 + 1 Opus | 92 s |
| browser-use 1482 | old | 3 | 1 | 1/1 | pass | 13 + 18 | 208 s |
| browser-use 1482 | new | 4 | 1 | 1/1 | pass | 13 + 12 | 167 s |
| browser-use 1482 | new+decide | 2 | 1 | 1/1 | pass | 13 + 12 + 1 Opus | 209 s |
| ragflow 5065 | old | 3 | 0 | 0/3 | block | 12 + 9 | 333 s |
| ragflow 5065 | new | 3 | 0 | 0/3 | block | 12 + 12 | 283 s |
| ragflow 5065 | new+decide | 2 | 0 | 0/3 | block | 12 + 9 + 1 Opus | 431 s |
| **Total** | **old** | 21 | 4 | 4/20 | | 216 | 1607 s |
| **Total** | **new** | 22 | 4 | 4/20 | | 207 | 1639 s |
| **Total** | **new+decide** | 20 | 4 | 4/20 | | 216 + 5 Opus | 1959 s |

**Decide effects** (`coverage.json` `decide`). Every review made exactly one decide call (`called: True`, `ok:
True`, cap $1.00), and none was retried.

| Item | Dismissed | Challenged | Missed |
|---|---|---|---|
| ComfyUI 7952 | 3 | 0 | 0 |
| browser-use 1482 | 1 | 0 | 0 |
| ragflow 5065 | 1 | 0 | 0 |
| vllm 19756 | 0 | 0 | 0 |
| langflow 6044 | 2 | 0 | 0 |

The rescore judged the 7 dismissed findings too: 2 of them matched a reference, so 2 of 7 dismissals were decide
errors. One was ComfyUI 7952's unused copied `normalize_path` helper, dismissed as "harmless clutter". That is the
item's only maintainability reference, which the old and new arms both covered. The other 5 dismissals were
duplicates of another finding or nits without behavioural effect.

**What the recall techniques did** (evidence in the new arms' RUN folders):
- T-01, SAST candidates: no analyzer hit fell on an added line in any of the 5 PRs (ComfyUI 7952 had 1 hit, outside
  the diff). It never fired.
- T-04, co-change: only langflow 6044 got a neighbour (1 file). The AACR snapshots have short histories. No main
  finding was in a co-change file.
- T-19, base reads: the base checkout path reached every finder and verifier prompt. Finders may not cite base lines,
  so the reports cannot show a finding that depended on them, and no new reference was covered.
- T-27, reasoning-first schema: prompt order only; its effect cannot be separated from finder variance.

**Decisions** (adoption rule from the wave plan: an arm that loses rescored F2 against old, or more than 0.02
precision, goes behind a switch):
- The new arm lost 0.002 F2 (one extra unmatched finding on browser-use 1482). That is inside judge and finder
  noise, but the rule applies. T-19, T-04 and T-01 showed no visible benefit, so each is now off by default, behind
  `ARBITER_BASE_READS=1`, `ARBITER_COCHANGE=1` and `ARBITER_SAST_CANDIDATES=1`. T-27 stays: it is brief text with no
  code path to switch.
- new+decide gained 0.002 F2 and 0.010 precision against old, so decide passes the rule. It stays opt-in
  (`--decide`), as planned. Its 2-in-7 wrong dismissals, one of them a maintainability reference, argue against
  making it the default.
- The union of two runs merged by location reached F2 0.240 against 0.196–0.198 for a single run: +1 reference
  (langflow 6044). That is the same direction as the T-03 re-judge (ledger T-03), on 5 more items.

### 3.10 Clef as the matching judge: calibration (2026-11-25)

Every main finding of the three wave 2a arms that has a reference in its file, deduplicated: 45 findings and 166
finding/reference pairs. Sonnet (the `aacr` judge prompt) named 13 of the pairs as matches. Clef and Clef-flash
then answered each pair alone ("same concern" or "different"), with their confidence.

| Model | Confidence cut | Pairs answered | Agree with Sonnet | Findings with no Sonnet call |
|---|---|---|---|---|
| Clef | none | 166 (100%) | 163 (98.2%) | — |
| Clef | 0.7 | 153 (92%) | 153 (100%) | 35/45 (78%) |
| Clef | **0.8 (default)** | 148 (89%) | 148 (100%) | 33/45 (73%) |
| Clef | 0.9 | 130 (78%) | 130 (100%) | 23/45 (51%) |
| Clef-flash | none | 166 (100%) | 162 (97.6%) | — |
| Clef-flash | 0.8 | 34 (20%) | 34 (100%) | — |
| Clef-flash | 0.9 | 0 | — | 0 |

Clef's 3 disagreements were matches Sonnet saw and Clef missed, all at confidence below 0.5. A finding goes to
Clef alone only when every one of its pairs clears the cut, so one doubtful pair sends the whole finding to Sonnet.
The calibration used about 1,300 neurons for Clef's 166 pairs, about 8 per pair; the 9,000-neuron daily share covers
roughly 1,000 pairs. With only 13 matches in the sample, the agreement on matches rests on few cases.

End to end, `arbiter eval aacr rescore` of the three wave 2a arms with `--judge auto` gave the same table as the
Sonnet-only rescore in §3.9 (every arm, union and decide dismissal count identical). Clef answered 152 pairs and
sent 12 low-confidence pairs, with their findings, to Sonnet.

A first run returned no Clef answers: one HTTP 429 was read as the daily quota and stopped Clef for the day. Only
Workers AI's daily-allocation error stops it now; a plain rate limit falls back for that one call.

### 3.11 Wave 2b (2026-11-25)

**Setup.** Haiku finders, Sonnet verifier, judge `auto` (Clef first, Sonnet for low-confidence pairs), `standard`
effort, `ocr` units, `ARBITER_JOBS=4`, all from branch `feat/wave2b-passes-decide`. The plan had four arms with two
interleaved repeats each, on all 20 AACR v2 Python PRs (93 references):

| Arm | What changes |
|---|---|
| `base` | nothing (master behaviour, one finder pass) |
| `k2` | `--finder-passes 2`: every per-unit finder twice, merged by location (T-03) |
| `k2d` | `k2` plus `--decide` |
| `sw` | `ARBITER_BASE_READS=1 ARBITER_COCHANGE=1 ARBITER_SAST_CANDIDATES=1` |

**What ran.** The user stopped the wave at 30 reviews: base-1 on all 20 PRs and k2-1 on the first 10. `k2d`, `sw`
and the second repeats never ran, so the run-to-run noise band is not measured (E-11), and the decide change and
the switched techniques have no new data. base-1's langflow 6044 review failed with exit 5 on a full disk
(`OSError: [Errno 28]`); arbiter's Go caches (26 GB, unused by Python reviews) were removed and the rest of the wave
ran with 30 GB free.

**Rescore** (base-1 and k2-1 judged together on their 10 shared PRs, 53 references; Clef answered 312 pairs, 18 went
to Sonnet):

| Arm | Findings | Matched (new refs) | References covered | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|---|
| base-1 | 37 | 11 | 11/53 | 0.297 | 0.208 | 0.244 | 0.221 |
| k2-1 | 51 | 14 | 15/53 | 0.275 | 0.283 | 0.279 | **0.281** |
| union of both runs | 88 | 15 | 16/53 | 0.170 | 0.302 | 0.218 | 0.262 |
| union, merged by location | 53 | 15 | 16/53 | 0.283 | 0.302 | 0.292 | 0.298 |

| Item | base-1 findings / covered | k2-1 findings / covered |
|---|---|---|
| ComfyUI 7952 | 4 / 1/5 | 7 / 3/5 |
| ComfyUI 8446 | 11 / 5/18 | 13 / 5/18 |
| ComfyUI 6033 | 0 / 0/3 | 0 / 0/3 |
| ComfyUI 9560 | 1 / 0/6 | 3 / 2/6 |
| ComfyUI 6542 | 1 / 1/2 | 1 / 1/2 |
| browser-use 1482 | 4 / 1/1 | 4 / 1/1 |
| browser-use 857 | 0 / 0/1 | 5 / 0/1 |
| browser-use 3172 | 3 / 2/2 | 5 / 2/2 |
| ragflow 7151 | 11 / 1/9 | 11 / 1/9 |
| ragflow 6691 | 2 / 0/6 | 2 / 0/6 |

k2 covered 4 more references (ComfyUI 7952 and 9560, +2 each) and lost none. Its own run summary had counted
browser-use 857 as 1/1; the joint rescore did not.

**Cost** on the 10 PRs: base-1 225 agent and 159 verifier calls (384), k2-1 429 and 216 (645, +68%). Review wall
time 6,074 s and 5,761 s: the extra calls run in parallel.

**base-1 against the previous version.** On the 8 PRs reviewed before (the newest earlier run of the code then
current, each with its own judge), base-1 covered 9 references against 12. Judging base-1's 28 panel-dropped
findings against the references showed 3 that would have covered 4: langflow 6652's empty-list check at line 96,
ComfyUI 9560's measured complexity rise 4 → 11 (2 references) and ComfyUI 6542's redundant branch. In each, the
voters confirmed the trigger, fact or redundancy and still voted FALSE_POSITIVE for small impact or a rule name
missing from `canon.md` (proposed fix: T-37). The other losses (ComfyUI 7952's unused `normalize_path` copy and the
"All Matches" groups) were finder misses, the variance k2 targets. Between wave 1 and this branch, `V.md` and
`findings.tally` did not change.

**Decisions:**
- T-03 two finder passes: **adopted as the default**. F2 0.281 against 0.221; precision fell 0.022, 0.002 past the
  plan's 0.02 bound and without a measured noise band. The user adopted it on three consistent results (the
  2026-11-25 re-judge, wave 2a's union, this rescore). `--finder-passes 1` restores one pass.
- A-16 decide: stays opt-in; the protection of backed maintainability findings is unit-tested only.
- T-01, T-04, T-19: unchanged, off by default; no new data.
- E-11: still open.

Two repeats per arm on 20 items was the plan; one run per arm on 10 items is what ran, so every difference here is
a single-run difference.

### 3.12 Refactorer on RefactorBench, 10-task trial (2026-11-27)

[RefactorBench](https://github.com/microsoft/RefactorBench) (ICLR 2025, Apache-2.0): 100 hand-written multi-file
Python refactoring tasks with AST-aware tests. It grades **fix** only (the task names the change), not **find**.
Trial: the `python-refactor` skill with `--request`, Sonnet, descriptive instructions, one run, 10 tasks I picked to
match the refactoring kinds adopted from it. Every task's grading tests failed before the edit.

| Task | Result | Grading tests | Time (s) |
|---|---|---|---|
| object-mro-lookup | solved | 3/3 | 92 |
| split-parse-apps-and-model-labels | solved | 5/5 | 99 |
| new-reference-context-graph-class | solved | 9/9 | 211 |
| move-hooks-sessions | solved | 7/7 | 44 |
| tcpclient-connect-params | solved | 6/6 | 168 |
| parameterize-gunzip | not solved | 5/9 | 222 |
| new-path-traversal-exception | not solved | 7/9 | 127 |
| combine-unpickle-task | not solved | 5/6 | 35 |
| option-parser-with-pretty-print | not solved | 4/5 | 214 |
| add-none-handling-duration-string | not solved | 2/3 | 36 |

Total 5/10 tasks, 53/62 tests. Three failures are exact-form grader expectations (a hand-written `__init__` where the
rulebook wants a dataclass; a test named `test_unpickle`; one exact import line). Two are real misses: a raise site
and a test import left unconverted, and a caller-side `None` check left in place (R13). Caveats: 10 hand-picked
tasks, one run, newer model than the paper (best published: 35% of 100 with file-named instructions). The runner's
own `grade` field is wrong (system Python lacked pytest); the numbers come from regrading with the arbiter venv.
Files: `~/relic/bench/runs/20261127002048/` (not tracked).

### 3.13 Top-20 AACR PRs by size, master against the previous version (2026-12-13)

**Setup.** The 20 largest AACR v2 PRs by `change_line_count` in arbiter's languages (6 Python, 5 TypeScript, 3
JavaScript, 6 Go; 319–971 changed lines, 191 references). Both arms: Haiku finders, Sonnet verifier, two finder passes,
state gate off, `standard` effort, `ocr` units, judge `auto`, `ARBITER_JOBS=4`, run at the same time from two worktrees
with separate snapshot caches. New = master `00d2c71` (#13 and #14); old = `58568af` (#12, the code behind the
2026-12-03/04 runs). One rescore judged both arms together (Clef first, Sonnet for low-confidence pairs).

| Arm | Findings | Matched (new refs) | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|
| old `58568af` | 115 | 29 | 0.252 | 0.157 | 0.194 | 0.170 |
| new `00d2c71` | 138 | 34 | 0.246 | 0.188 | 0.214 | 0.198 |
| union, merged by location | 170 | 41 | 0.241 | 0.230 | 0.236 | 0.232 |

References covered went from 30 to 36: 7 PRs better, 3 worse, 10 equal. Gains: gemini-cli 4828 (2 → 5), and one
each on Checkmate 2883, browser-use 3172, ComfyUI 7952, ComfyUI 9560, immich 17535 and langflow 6044. Losses: one
each on gofr 1617, gemini-cli 8154 and 8797. By language (covered / references, old → new): Python 12 → 16 / 45,
TypeScript 5 → 7 / 58, JavaScript 5 → 6 / 40, Go 8 → 7 / 48. Wall time 13,797 s against 14,277 s (+3 %).

Only 6 of the 20 had an earlier result (Python, wave 2b and 2026-11-26 runs, each with its own judge). On the 4 with a
two-pass run, the new arm covered 3/5 (7952, same), 5/18 (8446, 6 before), 2/6 (9560, 1 before) and 2/2 (3172, 1
before).

**Caveats.** One run per arm and the noise band is still unmeasured (E-11), so a ±1 reference change on a PR is within
the scatter seen before. The state gate was off, so #14 is not what moved the numbers; #13's intent-is-not-spec rule
(A-21) is the likely cause `[INFERENCE]`. Ledger E-23.

### 3.14 Verification switches T-70..T-75, live A/B (2026-12-20)

**Question.** Do the six verification switches (ledger T-70..T-75) raise review precision or recall?

**Setup.** Both arms ran branch `feat/verify-toolset` at `4060b98` from two worktrees with separate snapshot caches, at
the same time. The settings were Haiku finders, Sonnet verifier, two finder passes, state gate off, `standard` effort,
`ocr` units and `ARBITER_JOBS=4`. The **on** arm set all six switches (`ARBITER_PROOF_REPEATS=3`,
`ARBITER_TESTDIFF=1`, `ARBITER_DIFFCOV=1`, `ARBITER_APICHECK=1`, `ARBITER_MOVES=1`, `ARBITER_CI_LINT=1`); the
**off** arm set none. **on-switch** is the on arm with every finding a switch produced removed. It is a paired
counterfactual: on minus on-switch is the switches' own effect, with finder variance held fixed.

**Item choice.** A census first ran plan and gates with every switch on over the 15 Python/TypeScript AACR PRs of
§3.13 and the 24 seeded Python and TypeScript cases, with no model calls. An item went live only if a switch fired
on it. That left 2 AACR PRs (browser-use 3172, langflow 6044) and 10 seeded cases (python-01..04, python-06, ts-01,
ts-04, ts-05, ts-08, ts-09).

What the census found:
- T-74 never moved a 5-line block. Its only span was a 3-line rename in python-06.
- T-75 never fired: no item changes a workflow.
- On 7 AACR PRs the gates could not run: a dependency fetch failed, a coverage provider was missing, or `pytest`
  exited 2.
- The census also exposed a T-71 bug. Every TypeScript project reported "runner unsupported", because detected
  specs are `npm test`. Fixed in `4060b98` before the live runs.

**Cost** (omp sessions through a usage shim, API prices): both arms used 65.2M tokens, $34.74 (Haiku $2.51, Sonnet
$32.23). The pilot (ComfyUI 7952, one review) used 3.1M tokens, $2.69. The rescore cost $0.07. About 90 s of calls
were not recorded.

**Seeded** (10 cases, 12 `must` entries; deterministic scoring):

| Arm | Main | Matched | FP | Must hit | Precision | Recall |
|---|---|---|---|---|---|---|
| off | 18 | 10 | 8 | 11/12 | 0.556 | 0.917 |
| on | 24 | 10 | 14 | 11/12 | 0.417 | 0.917 |
| on-switch | 16 | 10 | 6 | 11/12 | 0.625 | 0.917 |

**AACR** (one joint rescore of the three arms, judge `auto`, 11 references):

| Arm | Findings | Matched (new refs) | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|
| off | 23 | 4 | 0.174 | 0.364 | 0.235 | 0.299 |
| on | 30 | 3 | 0.100 | 0.273 | 0.146 | 0.203 |
| on-switch | 16 | 2 | 0.125 | 0.182 | 0.148 | 0.167 |

**Per switch** (main findings the switch added in the on arm; matched = judged or scored against a reference):

| Switch | Seeded added / matched | AACR added / matched | Notes |
|---|---|---|---|
| T-70 proof repeats | 0 demoted | 0 demoted | One langflow proof was first rejected ("proof needs 3 runs, got 1"); the prover reran it and it held |
| T-71 test diff | 3 / 0 | 0 / 0 | All 3 are "already passes on base" nits on fixture tests; 2 on clean case ts-09. No regression fired |
| T-72 diff coverage | 4 / 0 | 9 / 1 | The match: langflow 6044 `serialization.py:19-21` unrun, the site of the `_serialize_str` truncation defect |
| T-73 API check | 1 / 0 | 5 / 0 | The seeded one is clean case python-06's intended rename; langflow's 4 are removed internal helpers |
| T-74 moves | no span | no span | |
| T-75 CI lint | no fire | no fire | |

**Reading.**
- Paired, the switches added 22 main findings, and 1 matched a reference (4.5%).
- On AACR, recall rose 0.182 → 0.273 (+1 reference, T-72) and precision fell 0.125 → 0.100.
- On seeded, recall was unchanged and precision fell 0.625 → 0.417.
- The unpaired off/on gap (AACR recall 0.364 against 0.273) is finder variance, not the switches. On langflow 6044
  the off arm covered 2 references and the on arm's own findings 0.

**Finder noise (E-11).** The off and on-switch arms ran the same finder code. They differ by 2 references and
0.049 precision on AACR, and by 0.069 precision on seeded. That is the scatter one run carries.

**Decisions** (rule in the ledger rows: adopt if recall drops ≤0.05 and precision does not fall):
- No switch passes; all six stay off.
- T-72 is the only one with a measured recall gain (+1 reference). The cost was 12 unmatched nits.
- T-70 changed no outcome.
- T-74 and T-75 have no data on these corpora.

**Caveats.** One run per arm, 2 AACR PRs and 10 seeded cases. The census picked the items, so they are the ones where
the switches could matter at all.

### 3.15 Verification switches T-70..T-75 at full corpus scale (2026-12-20)

**Question.** Does §3.14 hold on every Python and TypeScript item: all 39 AACR PRs (237 references) and all 24 seeded
cases?

**Method: no finder calls.** T-71, T-72, T-73 and T-75 only add gate findings. `final_gate` appends those after the
agents run, and no finder or verifier prompt sees them, so their effect is the switch findings added to a review's
findings. A review with all six switches on and the `fake` harness (no model calls) gives each item's switch findings.
T-74 shows in the plan as moved spans. Two scoring steps followed:
- **Hit rate.** All 28 AACR switch findings were judged against their PR's references (Sonnet judge). The 17 seeded
  ones were scored deterministically.
- **Baseline delta.** On the 15 AACR PRs with a §3.13 review (`20261212175051`, arm 1), one joint rescore scored
  baseline against baseline plus switches, which gives the change in precision and recall.

The only model cost was the judge (Clef first, then Sonnet), under $1.

**Coverage.**
- The sandbox was ready on 21 of 39 AACR PRs. On the other 18, a dependency install failed, so T-71 and T-72 could not
  run there; T-73 needs no install. That share is the real-world coverage of the test-running switches, not a defect
  of the run.
- Seeded: all 24 ready.

**AACR, baseline against baseline plus switches** (15 PRs with a §3.13 review, one joint rescore):

| Arm | Findings | Matched | Precision | Recall | F1 | F2 |
|---|---|---|---|---|---|---|
| baseline (§3.13) | 87 | 22 | 0.253 | 0.223 | 0.237 | 0.229 |
| + switches | 110 | 23 | 0.209 | 0.233 | 0.220 | 0.228 |
| + switches, deduplicated | 102 | 23 | 0.225 | 0.233 | 0.229 | 0.231 |

**Per switch** (all 39 AACR PRs and 24 seeded cases):

| Switch | AACR added / matched / new reference | Seeded added / matched | Hit rate against baseline precision (0.253 AACR, 0.556 seeded) |
|---|---|---|---|
| T-70 proof repeats | not measurable without finders, see below | — | — |
| T-71 test diff | 0 / 0 / 0 | 3 / 0 (2 on clean case ts-09) | 0 |
| T-72 diff coverage | 21 / 3 / 1 | 13 / 0 | 0.14 AACR, 0 seeded |
| T-73 API check | 7 / 1 / 0 | 1 / 0 (clean case python-06) | 0.14 AACR, 0 seeded |
| T-74 moves | 0 spans in 39 PRs | 1 span (python-06, a 3-line rename) | — |
| T-75 CI lint | no fire | no fire | — |

**T-70.**
- Measuring T-70 at scale needs live verifier runs, because the prover must rerun its commands. The kept runs cannot be
  replayed: proof test files are deleted with the worktree, and exec records do not separate a flaky command from the
  prover editing its proof file between runs.
- The live evidence is §3.14's, where 0 proofs were demoted.
- A full live run over the 39 PRs would cost about $285 at the §3.14 price per prompt character.

**Verdict.**

| Switch | Verdict | Reason |
|---|---|---|
| T-71 | drop | No regression fired on 63 items. Its 3 findings were false positives, 2 of them on a clean case. |
| T-72 | stays off | It is the only switch that found a reference no finder found (langflow 6044 `serialization.py:19`): +1 reference, AACR recall 0.223 → 0.233. Its precision of 0.14 lowers review precision (0.253 → 0.209 with all switches). Worth a retest as a verifier hint, not as a finding. |
| T-73 | drop | 1 of 8 findings matched, a reference the baseline already had. Most findings flag intended renames and internal helpers. |
| T-70 | stays off | No measured effect: 0 demotions live, and replay is not possible. It adds prover reruns at verifier cost. |
| T-74, T-75 | stay off | They never fired: these corpora have no moved blocks or workflow changes. |

No switch raises precision. On AACR, the switches together cost 0.03–0.04 precision for +0.01 recall.

### 3.16 T-70, T-74 and T-75 where they fire (2026-12-20)

**Question.** §3.15 left three switches without data: T-70 needs live proving, and T-74 and T-75 never fired. This
section benchmarks each one on the items where it can act.

**Fire census.** GitHub file patches of all 1,188 PRs of AACR (151), Martian golden (37) and SWR (1,000) went
through arbiter's own `moved_spans` (split into context-free hunks) and the workflow pattern. This used no clones and
no model calls.
- **T-74:** 9 PRs have a moved block of 5 or more lines (2 Martian, 7 SWR).
- **T-75:** 32 PRs change a workflow (2 AACR, 30 SWR).

**T-75: all 32 workflow PRs, no finder calls.** Plan, prepare and gates ran with only `ARBITER_CI_LINT=1` and the
fake harness. The findings were judged against the PR's references: the AACR judge for AACR, the official SWR judge
on the findings rendered as a review for SWR.

| Corpus | PRs it fired on | Findings | Matched a reference | Clean PRs it made look flawed |
|---|---|---|---|---|
| AACR | 1 of 2 | 6 | 0 | — |
| SWR, PRs with an issue | 4 of 11 | 18 | 0 of 6 references | — |
| SWR, clean PRs | 4 of 19 | 32 | — | 3 (astropy 16539, sympy 20471, sympy 26435) |

**T-74: 4 of the 9 move PRs, live and paired.** The 4 were scikit-learn 5195 and 29838, xarray 10150 and
requests 4066: the largest moves (94 moved of 999 changed lines). There was one review with T-74 off (Haiku finders,
Sonnet verifier, state off). The SWR judge scored it as reviewed and again with every main finding inside a moved span
removed, which is what T-74 drops, since units are reviewed independently. None of the 5 main findings lay in moved
code, so both scorings were identical: tp 0, fp 4, fn 9, and one judge failure on scikit-learn 5195. The run cost
5.9M tokens, $3.06.

**T-70: 3 AACR PRs and 6 seeded cases, live.** The items were ComfyUI 7952, langflow 6044 and browser-use 3172 (the
§3.13 PRs with the most proofs per changed line) plus python-01..04, ts-01 and ts-04. They ran with
`ARBITER_PROOF_REPEATS=3` and the same models.
- 28 E3/E4 proofs reached the report, 16 on AACR and 12 seeded. Each command ran 3 times; 0 were flaky and 0 findings
  were demoted.
- Removing the switch's effect leaves the same reports, so its accuracy effect is 0. It still pays for the reruns.
- With §3.14 added, 0 demotions overall.
- The run cost 32.8M tokens, $17.97.

**Verdict on T-70..T-75** (§3.14–§3.16):

| Switch | Effect on precision | Effect on recall | Verdict |
|---|---|---|---|
| T-70 proof repeats | 0 (0 of 28 proofs flaky) | 0 | delete: it pays for reruns with no effect |
| T-71 test diff | down: 3 findings, 0 matched | 0 (no regression on 63 items) | delete |
| T-72 uncovered lines | down: 0.14 per finding against 0.253 | +1 reference (0.223 → 0.233) | kept, off by default; retest as a verifier hint |
| T-73 API check | down: 1 of 8 matched | 0 new | delete |
| T-74 moves | 0 (no finding in moved code) | 0 | delete: fires on 9 of 1,188 PRs and changes nothing |
| T-75 CI lint | down: 56 findings, 0 matched; 3 clean PRs flawed | 0 | delete |

The five deleted switches were removed from the code on 2026-12-21; only T-72 (`ARBITER_DIFFCOV=1`) remains.

### 3.17 10 most complex AACR PRs: A/A noise, master vs 6676b9b, evolve controls (2026-12-22)

**Question.** How noisy is one review of a large PR, is the current code (master plus #34, #35, #36) better than
`6676b9b` (master before them), and does the `arbiter evolve` gate accept noise? Prerequisite for the evolve loop
(#31, ledger E-25, E-30) and the run-to-run variance (E-11).

**Setup.** Dev split of `eval/splits.json`: the 10 AACR PRs in Python, TS, JS, Go and Rust with the most changed
lines (owner rule: benchmarks on at most 10 PRs). Haiku finders, Sonnet verifier, `standard` effort, AACR judge.
The current arm ran from `feat/evolve` at `4dd5bb0`; the old arm reviewed with a `6676b9b` worktree
(`--review-from`) and was scored by the current scorer. A/A: three runs on all 10 PRs (run 2 on the last 5 PRs ran
on 2026-12-22 from `fix/sandbox-stale-worktree`, which is master plus the sandbox fix below).

| PR | refs | current covered (run 0, 1, 2) | old covered | Δ (mean current − old) | fp current | fp old |
|---|---|---|---|---|---|---|
| comfyanonymous/ComfyUI/pull/8446 | 18 | 5, 5, 5 | 6 | -1.0 | 10, 9, 10 | 12 |
| microsoft/typescript-go/pull/831 | 15 | 2, 1, 1 | 1 | +0.5 | 0, 0, 0 | 0 |
| langflow-ai/langflow/pull/6044 | 9 | 1, 2, 1† | 3 | -1.5 | 24, 28, 21 | 30 |
| google-gemini/gemini-cli/pull/4828 | 19 | 4, 4, 4 | 3 | +1.0 | 9, 9, 10 | 10 |
| bluewave-labs/Checkmate/pull/2883 | 25 | 4, 3, 6 | 4 | -0.5 | 13, 14, 8 | 14 |
| microsoft/typescript-go/pull/698 | 3 | 0, 0, 0 | 0 | +0.0 | 0, 0, 0 | 1 |
| ollama/ollama/pull/9746 | 15 | 1, 4, 3 | 3 | -0.5 | 12, 12, 14 | 10 |
| immich-app/immich/pull/17535 | 20 | 2†, 1, 1 | 2 | -0.5 | 4, 4, 4 | 1 |
| facebook/react/pull/32499 | 11 | 0, 0, 1 | 1 | -1.0 | 0, 0, 0 | 0 |
| gofr-dev/gofr/pull/1617 | 5 | 3, 2, 3 | 3 | -0.5 | 4, 5, 2 | 3 |
| **total** | 140 | 22, 22, 25 | 26 | -4.0 | 78.5 (mean of runs 0, 1) | 81.0 |

† The first attempts at immich run 0 and langflow run 2 exited 5 as internal failures, not withheld verdicts. The
usage watchdog had killed each review mid-run, so `sandbox.clean` never ran. On resume, `git clone` refused the
leftover `wt/` directory. `sandbox.prepare` now removes leftover worktrees first. Both reviews were re-run on
2026-12-22, and the table uses those results. Earlier versions of this section scored both as 0 covered, and
langflow's crash also counted as 0 unmatched findings.

**A/A noise.**

| Set | Runs | Precision per run | Recall per run | Cases whose covered count flips | Recall spread | MDE (per-case recall) |
|---|---|---|---|---|---|---|
| 10 PRs | K=3 | 0.216, 0.198, 0.258 | 0.157, 0.157, 0.179 | 7/10 | ±0.022 | 0.05 (paired; 0.131 unpaired) |

- The headline recall barely moves between runs (±0.022), but 7 of 10 PRs change their covered count: per-PR results
  are noisy, the sum is stable. Precision moves more (0.20 to 0.26) because a few PRs swing the unmatched-finding
  count by up to 12.
- MDE is 0.05 on the per-case recall scale at n=10, K=3, under #31's 0.20 target. It is the paired form the gate
  actually tests: `(z(1−α) + z(0.80))·sqrt(2·within/(K·n))` at the gate's one-sided α = 0.01, with `within` the mean
  per-PR variance across the A/A runs. The earlier 5-PR K=3 figure (0.092) came from the crashed langflow review and
  is withdrawn.
- The earlier formula, `2.80·sqrt(between/n + within/(n·K))` (two-sided 5%), gave 0.131. It charged the gate for
  the variance between PRs (0.022), which cancels in a case-by-case comparison; only the run-to-run variance (0.004)
  remains.
- 0.05 is a lower bound: it assumes an edit shifts every PR alike. A real brief edit helps some PRs and hurts others,
  and that spread adds to the noise; no candidate has reached the gate yet to measure it. Scaling with 1/sqrt(n):
  about 0.035 at 20 PRs and 0.029 at 30. Below 7 PRs the sign-flip test cannot reach α = 0.01 and `mde()` returns
  none.

**Current vs `6676b9b`.** Exact one-sided paired sign-flip tests over the 10 per-PR differences in covered
references (current = mean of runs 0 and 1):
- current better than old: p = 0.963; old better than current: p = 0.088.
- The current arm covers 22 of 140 references on average against 26 for the old commit, and makes slightly fewer
  unmatched findings (78.5 against 81.0).
- **Verdict: no improvement on these 10 PRs, and a decline that is not significant at α = 0.05.** langflow#6044
  accounts for 1.5 of the 4 references lost. The #36 work targets proofs, gates and brief rules that these 10 PRs
  barely exercise; the seeded cases built for it (§1) were not part of this run.

**Evolve controls.**
- `arbiter evolve null --permutations 200` on the K=3 A/A file: 0/200 accepts, bound 0.0241 (α = 0.01). The gate
  does not accept noise.
- Feedback for the cycle: a full seeded run on master `246ec0d` (all 49 cases, the whole feedback split) gave
  precision 0.55, recall 0.786, evolvability recall 0.538 and 2 findings on clean cases, in 36 minutes. Of the 11
  cases added in #36, only ts-13 was missed.
- `arbiter evolve cycle` (cycle `c20261222153001`, from the K=2 A/A file with immich re-run) ran on 2026-12-22. The
  proposer answered "no change" for the briefs and raised one non-brief issue (#40, merging duplicate findings);
  the cycle published the issue and ledger row E-32 (PR #41). With no candidates, screen, gate and confirm did not
  run, and the stop rule blocks the next cycle until a brief changes.

**Cost.** 42 PR reviews (32 A/A including the two re-runs, 10 old), the 49-case seeded run and one proposer call:
about 2 five-hour usage windows. The 2026-12-22 evening runs (seeded run, two re-runs, last 5 PRs of run 2, cycle)
took the 7-day usage from 45% to 53%.

### 3.18 Do deslop and unslop work? Planted recall and precision on real PRs (2026-12-23)

**Question.** deslop (MA-10, then on by default) and unslop (T-76, off) are deterministic detectors, so run-to-run
noise is not the issue. Each finding is labelled as true or false instead: recall on planted cases, then precision
on real PRs.

**Planted recall.** The 15 slop cases (§1.1) were reviewed twice from `feat/slop-proof`, once with
`ARBITER_DESLOP=1 ARBITER_UNSLOP=1` and once with both off. Seven reviews first failed on a rate limit (429, after
the 5-hour window passed 99%) and were re-run; the table merges both result files per arm.

| Case | Detectors on: must hit (main, matched) | Detectors off |
|---|---|---|
| python-18 module-cycle | 1/1 (2, 2) | 1/1 (1, 1) |
| python-19 tangle | 1/1 (2, 1) | 0/1 (0, 0) |
| python-20 field-leak | 1/1 (2, 2) | 1/1 (2, 2) |
| python-21 shallow-module | 1/1 (3, 1) | 0/1 (2, 0) |
| python-22 time-in-test | 1/1 (4, 1) | 1/1 (2, 1) |
| ts-17 module-cycle | 1/1 (2, 1) | 0/1 (0, 0) |
| ts-18 tangle | 1/1 (1, 1) | 0/1 (0, 0) |
| ts-19 field-leak | 1/1 (2, 2) | 1/1 (2, 2) |
| ts-20 shallow-module | 1/1 (4, 2) | 0/1 (2, 0) |
| ts-21 time-in-test | 1/1 (2, 1) | 0/1 (1, 0) |
| ts-23 wiring dropped field | 1/1 (3, 2) | 1/1 (3, 1) |
| **planted, total** | **11/11** | **5/11** |
| 4 clean twins: findings | 2 (python-24, both from LLM finders) | 3 |

- With the detectors on, every planted pattern is found. Without them, the finders miss tangle, shallow-module and
  the TS cycle and timer cases. That is 6 cases won and 0 lost, a one-sided sign test of p = 1/64 ≈ 0.016.
- No detector finding landed on a clean twin. The clean-case findings come from the LLM finders in both arms.
- The finders catch field leaks, the Python cycle and the dropped wiring on their own.

**Precision on real PRs.** `arbiter eval slop harvest` runs the detectors with no LLM. It covers the head and base
of all 48 Python, TypeScript and JavaScript AACR positive PRs, per project root as the review does. It keeps what
the PR adds: 398 findings in 20 PRs (deslop 37, unslop UI detector 28, unslop wiring 333; 4 PRs partial, where a
second language had no project marker). `arbiter eval slop label` asks the Sonnet judge per finding whether it is a
real problem the PR introduced that a senior reviewer would flag before merge, and whether it matches an AACR
reference comment. It labels at most 10 findings per PR and detector (seeded sample), so langflow#5388's 116
findings do not dominate.

| Detector | Labelled | Valid | Precision | 95% CI (Wilson) | Macro over PRs | Matched reference |
|---|---|---|---|---|---|---|
| deslop | 37 | 3 | 0.081 | 0.028-0.213 | 0.071 (16 PRs) | 0 |
| unslop wiring | 80 | 8 | 0.100 | 0.052-0.185 | 0.068 (12 PRs) | 0 |
| unslop UI detector | 24 | 9 | 0.375 | 0.212-0.573 | 0.29 (5 PRs) | 0 |

- By rule:
  - deslop: tangle 0/12, field-leak 0/8, module-cycle 1/12, time-in-test 2/5.
  - wiring: handler 4/54, id 1/16, testid 2/6, link 1/4.
  - UI detector: clickable-div 6/8 and focus-removed 2/3 are the strong rules. transition-all, reduced-motion and
    placeholder-label are 0/8 together.
- Why deslop and wiring fail, from the judge's reasons:
  - A cycle or tangle that existed before the PR counts as new when the PR changes its membership. deslop's key
    lists the members, so for example a 99-member tangle in langflow became "new".
  - Wiring reports every entry of a deleted or moved file.
  - Wiring reports a handler the PR re-added inline under the same event.
- The judge is from the Sonnet family and has no human calibration yet (#38). `label` wrote a 20-finding human
  spot-check sheet, `eval/results/slop-20261222183522-spotcheck.md`. It is local and not committed (376 KB of
  context).

**Verdict.**
- **deslop:** it works on planted patterns, but on real PRs 92% of its findings are false. That is below the
  MA-10 rule of 0.3. The owner decided structural diagnostics serve refactoring, not review. deslop is
  **removed from the review** (MA-10 dropped). It stays in python-refactor (MA-11) and `arbiter slop`, and the
  harvest no longer runs it. The planted Python 18-22 and TypeScript 17-21 cases now measure what the review finds
  without it: 4/10 in the off arm above.
- **unslop wiring:** at 0.10 it is far below arbiter's own precision (0.20-0.26 per run on the dev PRs, §3.17).
  It moved to its own switch, `unslop_wiring`, which stays off. It now skips files the PR deletes and a handler
  whose event HEAD still binds as often as base. Those were the two largest groups of false findings above. The
  change has not been re-measured.
- **unslop UI detector:** at 0.375 it is above arbiter's own precision. It is now **on by default** (`unslop=1`),
  with a wide interval (24 findings, 5 PRs).
- **UI detector in the review, default options** (TypeScript 25-28, one review each):
  - Its findings reach the report: 2/2 planted cases hit, as clickable-div at lines 14 and 15 and focus-removed at
    line 13, all on the a11y axis. It added nothing to the clean twins. Their one finding each came from an LLM
    finder about test strength.
  - The first run of this check found two bugs, both now fixed. Every detector rule was put on the idiom axis, so
    the scorer could not match an a11y reference. And `final_gate` folded the clickable-div hits into a nearby
    agent finding about a different problem, so the hits disappeared from the report. Now a UI rule (a11y or
    design axis) stays its own finding unless the agent finding is on the same axis.

**Cost.** The harvest used no tokens and took about 15 minutes. Labelling took 141 judge calls. The seeded runs
took 37 reviews (30 plus 7 re-runs).

**Re-measure after the decisions (2026-12-23).**
- **What was re-run:** the harvest on the same 48 PRs, with the wiring fixes and with the detector limited to the
  severities the review reports (critical and noticeable). Judge labels carried over by PR, file, line and
  message; only 1 finding needed a new label.

| Detector | Findings | Labelled | Precision | 95% CI | Macro over PRs |
|---|---|---|---|---|---|
| UI detector, as the review reports it | 17 | 17 | 0.529 | 0.31-0.74 | 0.40 (5 PRs) |
| wiring check, after the fixes | 146 (was 333) | 57 | 0.228 (was 0.100) | 0.14-0.35 | 0.137 (10 PRs) |

- **Why the UI detector's number rose:** the earlier 0.375 included unslop's minor rules: transition-all,
  reduced-motion, glow, pulse and vague-button. They were 0 valid out of 11, and the review never reports them.
  Among the reported rules, clickable-div is 6 of 9 valid and focus-removed 2 of 3.
- **Wiring check:**
  - The two fixes removed 56% of its findings and doubled its precision. Pooled, it now sits at the bottom of
    arbiter's own range (0.20-0.26).
  - Macro precision over PRs stays low, because most of what is left is deliberate feature removal.
  - It stays off.
- **UI detector on by default, in real reviews:** one review of each TS/JS dev PR (`aacr-20261223020102`),
  compared with the A/A runs above, which had it off:

| PR | Covered, on | Covered, A/A | Unmatched, on | Unmatched, A/A |
|---|---|---|---|---|
| gemini-cli#4828 | 5 | 4, 4, 4 | 6 | 9, 9, 10 |
| react#32499 | 1 | 0, 0, 1 | 0 | 0, 0, 0 |
| immich#17535 | 2 | 2, 1, 1 | 1 | 4, 4, 4 |
| Checkmate#2883 | 5 | 4, 3, 6 | 9 | 13, 14, 8 |

- **The detector itself added nothing to these four PRs.** It ran on every TypeScript root, at base and head, and
  found no critical or noticeable rule on an added line. So the differences in the table come from run noise and
  the code merged since the A/A runs, not from the detector. Turning it on cost no precision here, but four PRs
  cannot show a gain.
- **It failed once, on immich.** The PR deletes TypeScript files, and the detector exits 1 on a path it cannot
  read, which dropped every finding for that root. It now gets only the files HEAD still has.

### 3.19 Did 2026-12-23's changes lower accuracy? 20 complex AACR PRs (2026-12-23)

**Question.** #39-#47 changed the review: deslop was removed, the UI detector turned on, the wiring check got its
own switch, and duplicate design findings now merge. Did recall or precision drop?

**Setup.**
- Arms: master `a4ab87c` against `246ec0d`, the code before these changes. Both were scored by the current judge.
- PRs: the 20 most complex AACR PRs outside the held-out split, by changed lines.
  - The dev split: ranks 1-10, 554-971 lines.
  - Ranks 21-30: 213-312 lines.
  - Ranks 11-20 are held-out and stay unscored until a candidate is confirmed.
- Runs: new, one review per PR. Old: on dev, the mean of the three A/A runs (§3.17); on ranks 21-30, one review per
  PR with `--review-from` a `246ec0d` checkout.

| PR | Set | Refs | Covered, new | Covered, old | Unmatched, new | Unmatched, old |
|---|---|---|---|---|---|---|
| typescript-go#831 | dev | 15 | 1 | 1.33 | 0 | 0 |
| typescript-go#698 | dev | 3 | 0 | 0 | 0 | 0 |
| gofr#1617 | dev | 5 | 2 | 2.67 | 5 | 3.67 |
| ComfyUI#8446 | dev | 18 | 5 | 5 | 9 | 9.67 |
| gemini-cli#4828 | dev | 19 | 3 | 4 | 11 | 9.33 |
| react#32499 | dev | 11 | 1 | 0.33 | 1 | 0 |
| immich#17535 | dev | 20 | 2 | 1.33 | 2 | 4 |
| ollama#9746 | dev | 15 | 5 | 2.67 | 14 | 12.67 |
| Checkmate#2883 | dev | 25 | 5 | 4.33 | 11 | 11.67 |
| langflow#6044 | dev | 9 | 3 | 1.33 | 22 | 24.33 |
| gofr#1681 | 21-30 | 4 | 2 | 1 | 3 | 4 |
| gofr#1325 | 21-30 | 2 | 1 | 1 | 3 | 3 |
| gofr#1355 | 21-30 | 3 | 2 | 3 | 2 | 3 |
| gemini-cli#4163 | 21-30 | 1 | 0 | 0 | 1 | 2 |
| gemini-cli#5819 | 21-30 | 10 | 1 | 3 | 4 | 7 |
| immich#14777 | 21-30 | 7 | 1 | 1 | 1 | 0 |
| immich#18043 | 21-30 | 6 | 0 | 0 | 3 | 1 |
| immich#17879 | 21-30 | 7 | 1 | 1 | 6 | 5 |
| Checkmate#1897 | 21-30 | 7 | 2 | 1 | 5 | 8 |
| union#3414 | 21-30 | 13 | 2 | 0 | 8 | 9 |
| **total** | | 200 | **39** | **34.0** | **111** | **117.3** |

**Result.**
- **Recall:** 39 against 34.0 covered references out of 200 (0.195 against 0.170).
  - Per-case recall changed by +0.013 on average: 8 PRs up, 5 down, 7 tied.
  - An exact one-sided sign-flip test gives p = 0.67 for "new is worse", so there is no evidence of a drop.
  - The one-sided 95% lower bound on the change is -0.038, inside the paired MDE (§3.17).
- **Precision:** new 0.25 on dev and 0.234 on ranks 21-30. Old: the A/A runs gave 0.198-0.258 on dev, and the
  single run gave 0.208 on ranks 21-30. Unmatched findings fell from 117.3 to 111.
- **Largest single drop:** gemini-cli#5819, 3 to 1 covered. One review per arm cannot separate that from run noise
  (§3.17: 7 of 10 PRs change their covered count between identical runs).
- **Verdict:** accuracy did not drop. If anything, recall and precision are slightly up.

**Cost.** 30 reviews (20 new, 10 old), run in parallel with the evolve cycle's gate. The 7-day usage went from 88%
to 99%. The cycle was paused (SIGSTOP) so this check could finish. It resumes with `arbiter evolve cycle --resume
c20261223045558` after the weekly reset.

## 4. Verdict-level view (r2)

- Of the 15 functional bug cases, 10 ended with a BLOCK verdict.
- In 4 of the other 5, arbiter found and proved the bug, but the verifier panel rated it should-fix:
  - python-01: pagination off-by-one
  - python-02: mutable default and swallowed exception
  - rust-01: panic on bad port
  - rust-02: length truncation
- In the fifth, go-02, the true finding never reached the main section (see §5).
- No clean case blocked or produced a main finding.

## 5. Threats to validity

- **Tuned on the test set.** Briefs were revised twice using the same 28 cases they are scored on. r1 and r2 precision is optimistic. A held-out set is the first roadmap item.
- **Synthetic bugs are easier than real ones.** `[DV-S4]` reports F1 0.847 on synthetic bugs against 0.066 on real PRs. The seeded corpus measures plumbing and filtering, not real-world recall. The Martian sample is the real-world check, and it is small.
- **Axis matching is strict.** A real defect reported on an axis the corpus does not list counts as a false positive (4 of 13 in r2), so precision is a lower bound for "correct findings".
- **One judge, one sample.** Martian scoring used one LLM judge and 9 PRs.
- **The merge rule hid one true finding.** go-02 in r2 lost its true finding because of the location-merge rule.
  - A3 reported a security finding 2 lines from the shadowed `err` and became the representative. The panel disputed it, and the merged finding went to "Suspected".
  - The rule picks the highest-priority axis, not the best-supported claim. Fixing it is a Python-plan item.
- **Non-determinism.** Every run was done once; variance across runs was not measured.
- **No token counts.** Cost is approximated by model calls and wall time.

## 6. Result files

The score files for every run reported here are tracked in git under [`eval/scores/`](../eval/scores/). Each holds
the summary (precision, recall, model, effort) and one row per case or PR. For seeded runs, each row also lists the
unmatched findings.

| File | Run |
|---|---|
| [`seeded-20261121045059.json`](../eval/scores/seeded-20261121045059.json) | seeded r0 |
| [`seeded-20261121073701.json`](../eval/scores/seeded-20261121073701.json) | seeded r1 |
| [`seeded-20261121082622.json`](../eval/scores/seeded-20261121082622.json) | seeded r2 (current briefs) |
| [`seeded-20261121090807.json`](../eval/scores/seeded-20261121090807.json) | seeded, Haiku |
| [`martian-sentry-20261121083041.json`](../eval/scores/martian-sentry-20261121083041.json) | Martian sentry |
| [`martian-grafana-20261121092410.json`](../eval/scores/martian-grafana-20261121092410.json) | Martian grafana |
| [`martian-cal_dot_com-20261121171127.json`](../eval/scores/martian-cal_dot_com-20261121171127.json) | Martian cal.com, rerun after the rate limit reset |
| [`martian-sentry-20261122152534.json`](../eval/scores/martian-sentry-20261122152534.json) | Martian sentry PRs 4–10 (4 scored, 3 rate-limited) |
| [`swr-20261122154039.json`](../eval/scores/swr-20261122154039.json) | SWR-Bench, partial (12 of 40 scored) |
| [`seeded-20261123142051.json`](../eval/scores/seeded-20261123142051.json) | Matrix H+S, seeded Python+TS |
| [`seeded-20261123192323.json`](../eval/scores/seeded-20261123192323.json) | Matrix S+S, seeded Python+TS |
| [`martian-sentry-20261123142140.json`](../eval/scores/martian-sentry-20261123142140.json) | Matrix H+S, Martian sentry |
| [`martian-sentry-20261123192349.json`](../eval/scores/martian-sentry-20261123192349.json) | Matrix S+S, Martian sentry |
| [`martian-cal_dot_com-20261123162336.json`](../eval/scores/martian-cal_dot_com-20261123162336.json) | Matrix H+S, Martian cal.com |
| [`martian-cal_dot_com-20261123233602.json`](../eval/scores/martian-cal_dot_com-20261123233602.json) | Matrix S+S, Martian cal.com |
| [`swr-20261123031300.json`](../eval/scores/swr-20261123031300.json) | Matrix H+S, SWR-Bench, first 28 of 40 |
| [`swr-20261123144505.json`](../eval/scores/swr-20261123144505.json) | Matrix H+S, SWR-Bench, remaining 12 |
| [`swr-20261123195901.json`](../eval/scores/swr-20261123195901.json) | Matrix S+S, SWR-Bench, all 40 |
| [`aacr-20261124033739.json`](../eval/scores/aacr-20261124033739.json) | Wave 1 spot check, old arm, AACR ComfyUI 9560 |
| [`aacr-20261124040208.json`](../eval/scores/aacr-20261124040208.json) | Wave 1 spot check, new arm, AACR ComfyUI 9560 |
| [`aacr-20261124042829.json`](../eval/scores/aacr-20261124042829.json) | Wave 1 spot check, new arm with `hier`, AACR ComfyUI 9560 |
| [`aacr-20261124102355.json`](../eval/scores/aacr-20261124102355.json) | Wave 1, old arm, AACR ComfyUI 7952 and ragflow 7151 |
| [`aacr-20261124103609.json`](../eval/scores/aacr-20261124103609.json) | Wave 1, new arm, AACR ComfyUI 7952 and ragflow 7151 |
| [`aacr-20261124122426.json`](../eval/scores/aacr-20261124122426.json) | Wave 1, old arm, AACR ComfyUI 8446, langflow 6044 and 6652 |
| [`aacr-20261124134825.json`](../eval/scores/aacr-20261124134825.json) | Wave 1, new arm (with review fixes), AACR ComfyUI 8446, langflow 6044 and 6652 |
| [`martian-sentry-20261124034041.json`](../eval/scores/martian-sentry-20261124034041.json) | Wave 1 spot check, old arm, sentry-greptile 3 |
| [`martian-sentry-20261124040537.json`](../eval/scores/martian-sentry-20261124040537.json) | Wave 1 spot check, new arm, sentry-greptile 3 |
| [`martian-cal_dot_com-20261124035405.json`](../eval/scores/martian-cal_dot_com-20261124035405.json) | Wave 1 spot check, old arm, cal.com 8330 |
| [`martian-cal_dot_com-20261124041504.json`](../eval/scores/martian-cal_dot_com-20261124041504.json) | Wave 1 spot check, new arm, cal.com 8330 |
| [`aacr-20261124184936.json`](../eval/scores/aacr-20261124184936.json) | Wave 2a, old arm, 5 AACR Python PRs |
| [`aacr-20261124191715.json`](../eval/scores/aacr-20261124191715.json) | Wave 2a, new arm |
| [`aacr-20261124194523.json`](../eval/scores/aacr-20261124194523.json) | Wave 2a, new+decide arm |
| [`aacr-rescore-20261124202048.json`](../eval/scores/aacr-rescore-20261124202048.json) | Wave 2a, one-pass rescore of the three arms plus the union |
| [`aacr-20261125032710.json`](../eval/scores/aacr-20261125032710.json) | Wave 2b, base-1 (one finder pass), 20 AACR Python PRs |
| [`aacr-rescore-20261125073536.json`](../eval/scores/aacr-rescore-20261125073536.json) | Wave 2b, one-pass rescore of base-1 and k2-1 on their 10 shared PRs, plus the union |
| [`aacr-20261212175051.json`](../eval/scores/aacr-20261212175051.json) | §3.13 top-20 by size, new arm (master `00d2c71`) |
| [`aacr-20261212175051-old.json`](../eval/scores/aacr-20261212175051-old.json) | §3.13 top-20 by size, old arm (`58568af`); same start second as the new arm, renamed |
| [`aacr-rescore-20261212220233.json`](../eval/scores/aacr-rescore-20261212220233.json) | §3.13 joint rescore of both arms plus the union |
| [`aacr-20261220024829-pilot.json`](../eval/scores/aacr-20261220024829-pilot.json) | §3.14 cost pilot, off settings, AACR ComfyUI 7952 |
| [`aacr-20261220033739-off.json`](../eval/scores/aacr-20261220033739-off.json) | §3.14 off arm, AACR browser-use 3172 and langflow 6044 |
| [`aacr-20261220033741-on.json`](../eval/scores/aacr-20261220033741-on.json) | §3.14 on arm (all six switches) |
| [`aacr-rescore-20261220045819.json`](../eval/scores/aacr-rescore-20261220045819.json) | §3.14 joint rescore of off, on and on-switch |
| [`seeded-ab-20261220.json`](../eval/scores/seeded-ab-20261220.json) | §3.14 seeded rows of both arms, 10 cases |
| [`switch-scale-20261220.json`](../eval/scores/switch-scale-20261220.json) | §3.15 switch findings, sandbox status and moved spans of 39 AACR PRs and 24 seeded cases |
| [`aacr-rescore-20261220151223.json`](../eval/scores/aacr-rescore-20261220151223.json) | §3.15 baseline (§3.13 arm 1) against baseline plus switch findings, 15 PRs |
| [`aacr-rescore-20261220151336.json`](../eval/scores/aacr-rescore-20261220151336.json) | §3.15 switch findings alone, 39 PRs |
| [`switch-live-20261220.json`](../eval/scores/switch-live-20261220.json) | §3.16 fire census of 1,188 PRs, T-75 findings and judge, T-74 paired scores, T-70 proofs and demotions |

Four earlier Martian files are not tracked: one per repo, plus a second for cal.com. The API rate limit made agents fail in all four, and the reruns above replace them.

Every review's full RUN directory (plan, prompts, votes, proofs, exec records, `report.md`) stays in
`eval/results/runs/<timestamp>/<case>/` and `eval/results/martian/<timestamp>/<pr>/`. Git ignores these because
they are large, so they exist only on the machine that ran them. `arbiter eval` writes new score files to
`eval/results/`; copy them into `eval/scores/` when they are reported.

Reproduce with:

```bash
uv run arbiter eval seeded build && uv run arbiter eval seeded run --effort standard
uv run arbiter eval martian fetch && uv run arbiter eval martian run --repo sentry --limit 3
```
| [`aa-20261222021738.json`](../eval/scores/aa-20261222021738.json) | §3.17 A/A, current code, K=3 on the 10 dev PRs |
| [`aa-20261222021738-vs-old.json`](../eval/scores/aa-20261222021738-vs-old.json) | §3.17 per-PR table, K=3 on 10 PRs, current vs 6676b9b tests |
| [`aacr-20261222043320-old6676b9b.json`](../eval/scores/aacr-20261222043320-old6676b9b.json) | §3.17 6676b9b on the 10 dev PRs |
| [`null-20261222101848.json`](../eval/scores/null-20261222101848.json) | §3.17 evolve null control, 200 permutations |
| [`null-20261222171836.json`](../eval/scores/null-20261222171836.json) | §3.17 null control on the K=3, 10-PR A/A file: 0/200 |
| [`slop-20261222183522.json`](../eval/scores/slop-20261222183522.json) | §3.18 harvest on 48 AACR PRs with judge labels (labelled findings only) |
| [`seeded-20261222182049.json`](../eval/scores/seeded-20261222182049.json), [`seeded-20261222194911.json`](../eval/scores/seeded-20261222194911.json) | §3.18 slop cases, detectors on (second file: 429 re-runs) |
| [`seeded-20261222182054.json`](../eval/scores/seeded-20261222182054.json), [`seeded-20261222194914.json`](../eval/scores/seeded-20261222194914.json) | §3.18 slop cases, detectors off (second file: 429 re-runs) |
| [`seeded-20261223013242.json`](../eval/scores/seeded-20261223013242.json) | §3.18 UI cases ts-25..28, default options (UI detector on) |
| [`slop-20261223024043.json`](../eval/scores/slop-20261223024043.json) | §3.18 re-measure: wiring after its fixes, UI detector at the review's severities |
| [`aacr-20261223020102.json`](../eval/scores/aacr-20261223020102.json) | §3.18 the 4 TS/JS dev PRs with the UI detector on by default |
| [`aacr-20261223092951.json`](../eval/scores/aacr-20261223092951.json), [`aacr-20261223093011.json`](../eval/scores/aacr-20261223093011.json) | §3.19 master `a4ab87c` on dev and on ranks 21-30 |
| [`aacr-20261223093032.json`](../eval/scores/aacr-20261223093032.json) | §3.19 `246ec0d` on ranks 21-30 |
