# Metrics, SLOs and golden signals: what should a change emit, what must it not break, and how can review prove it?

Date: 2026-12-12. Keys: `[MT-n]`. Ledger: T-62. Issue: #16.

## 1. Scope and reading depth

The questions come from the T-62 topic card:
1. What are the four golden signals, RED, USE, SLOs and error budgets, and what goes wrong with metric cardinality?
2. What must a change emit, and how can review spot a removed or renamed metric that alerts depend on?
3. How do metric-based release gates (error-budget policies) work?

The sources, and how far each was read:

- **Google SRE book and workbook** `[MT-1]`…`[MT-6]`, fetched 2026-12-12 from sre.google.
  - Read in full: chapter 6 "Monitoring Distributed Systems" `[MT-1]` and appendix B "Example Error Budget Policy" `[MT-5]`.
  - Read up to and including "approach 6": workbook chapter 5 "Alerting on SLOs" `[MT-4]`. The low-traffic section was not read.
  - Searched as docs pages for their SLI, SLO and error-budget passages: book chapter 4 `[MT-2]`, workbook chapter 2 `[MT-3]` and workbook chapter 16 "Canarying Releases" `[MT-6]`.
- **Prometheus docs** `[MT-7]`…`[MT-9]`:
  - "Metric and label naming" `[MT-7]` and "Instrumentation" `[MT-8]`: read in full.
  - "Unit testing for rules" `[MT-9]`: read as a docs page, then used in an example.
- **RED and USE.**
  - RED `[MT-10]` is second-hand: a Grafana blog post that reports Tom Wilkie's talk. The talk itself was not read.
  - USE `[MT-11]`: Brendan Gregg's page, definitions section.
- **OpenTelemetry specs** `[MT-12]`…`[MT-14]`: read as docs pages, the HTTP metrics, general metrics and telemetry stability sections.
- **Tools.**
  - pint `[MT-15]`: the `promql/series` check page and the README.
  - Cloudflare's blog post that introduced pint `[MT-16]`: read in full.
  - Weaver `[MT-17]`, Sloth `[MT-18]`, Pyrra `[MT-19]`, OpenSLO `[MT-20]`: README only.
  - Argo Rollouts analysis `[MT-21]`: docs page.
  - Prometheus client libraries `[MT-22]`, `[MT-23]`: README, plus the Go `testutil` package used in an example.
  - GitHub metadata was read on 2026-12-12 with `gh api`.
- **Papers** `[MT-24]`, `[MT-25]`: abstracts only, from the arXiv API on 2026-12-12. A search for a measured study of renamed metrics breaking alerts found none. The only evidence on that failure mode is practitioner experience `[MT-16]`.
- **Not read.**
  - Context7 was not used, because every library fact here comes from the official docs pages above or from running the library.
  - The SRE workbook's chapter 4 "Monitoring" and Grafana `mimirtool analyze` were not read. No claim rests on them.
- **Repo facts** were checked by `grep` on 2026-12-12:
  - arbiter (`skills/arbiter-review/references/agents/A2.md`, `A8.md`, `docs/methodology.md`, `skills/e2e-design/SKILL.md`);
  - devrem (`agents/release-engineer.md`, `skills/planner/references/issue-template.md`);
  - remembrance (`go.mod`, `configs/`).

## 2. What it is

A **metric** is a number a running program keeps up to date: a counter (requests served, failures), a gauge (queue length) or a histogram (latency counts in buckets). A monitoring system such as Prometheus reads these numbers every few seconds and stores each distinct name-plus-labels combination as a *time series* `[MT-7]`. Alerts and dashboards are queries over those series.

Terms used below:
- **PromQL** is Prometheus's query language. An *alerting rule* is a PromQL expression plus a name; the alert fires while the expression returns at least one series. A *recording rule* stores a PromQL result under a new metric name so other rules can reuse it `[MT-4]` `[MT-9]`.
- An alert's **`for:`** option makes it fire only after its expression has held for that long `[MT-4]`.
- **Exposition text** is the plain-text page (`/metrics`) a program serves for Prometheus to scrape. `promtool check metrics` lints it: its help text (promtool 3.5.0) reads "Pass Prometheus metrics over stdin to lint them for consistency and correctness".
- **pint** is a Prometheus rule linter. It grades each problem with a severity; `Bug` and above make it exit non-zero `[MT-15]` (observed in `py-renamed-metric/pint-head-old-alerts.out`).
- **E1 and E4** are arbiter's proof rungs (`docs/methodology.md`, rung table): E1 is a compiler, linter or measured fact (deterministic tool output); E4 is a repro test that fails before the fix and passes after.

There are four standard checklists for *which* metrics to keep:

- **The four golden signals** `[MT-1]`:
  - **latency** (time to serve a request; track failed requests' latency separately);
  - **traffic** (demand, such as requests per second);
  - **errors** (failed requests, whether failed explicitly, implicitly with wrong content, or by policy, such as "slower than 1 s");
  - **saturation** (how "full" the service is).

  "If you can only measure four metrics of your user-facing system, focus on these four" `[MT-1]`.
- **RED** gives the same idea per service: **R**ate, **E**rrors, **D**uration `[MT-10]`.
- **USE** gives it per resource (CPU, disk, bus): **U**tilization, **S**aturation, **E**rrors `[MT-11]`.
- **SLI, SLO and error budget** turn metrics into a promise:
  - An **SLI** (service level indicator) is "a carefully defined quantitative measure of some aspect of the level of service" `[MT-2]`. The workbook recommends one form for it: good events divided by total events `[MT-3]`.
  - An **SLO** (objective) is the target for that ratio over a window, for example 99.9% over four weeks `[MT-2]` `[MT-3]`. The burn-rate numbers below come from the workbook, which uses a 30-day window `[MT-4]`.
  - The **error budget** is 1 minus the SLO. At 99.9% and 1,000,000 requests in four weeks, the budget is 1,000 failed requests `[MT-5]`.
  - The **burn rate** is how fast the budget is being spent. A burn rate of 1 uses exactly the whole budget by the end of the window; at 99.9%, a burn rate of 1,000 (100% errors) empties a 30-day budget in 43 minutes `[MT-4]`.

What this technique checks for a code change:
- **Emit.** A new failure mode needs a counter, or the error SLI cannot see it.
- **Keep.** An alert or dashboard depends on a metric's name, labels and unit. If a change renames or removes the metric, the alert's PromQL expression matches no series and returns an empty result, not an error, so the alert can never fire `[MT-16]`.
- **Bound.** A label whose values come from unbounded input (user id, raw URL) multiplies series without limit.
- **Gate.** A release goes forward only while the error budget is not spent.

What it cannot see:
- A metric says how often something happened, not whether the answer was right. Wrong content served with HTTP 200 needs an end-to-end test `[MT-1]`.
- Most of the checks need the alert rules, dashboards or a live Prometheus. A diff that holds only application code cannot show which names are depended on. [INFERENCE]

**Smallest example** (`research/examples/metrics-slo/py-renamed-metric/`).
- **The change.** A refactor renames `checkout_orders_failed_total` to `checkout_failures_total`. The alert `CheckoutFailuresHigh` still divides the old name's rate by the request rate.
- **Code-only view.** Diffing the names the code exposes, before and after, shows the old name vanish.
- **Against live data.** pint runs against a Prometheus that scraped the new code. It reports:
  `Bug: query on nonexistent series (promql/series) … didn't have any series for the checkout_orders_failed_total metric in the last 1w`.
  pint exits 1.
- **After the fix.** With the alert updated to the new name, the Bug is gone and pint exits 0.

## 3. Findings

**F1. The golden signals and RED are a minimum, and symptoms page, causes do not.**
- The SRE book pages humans on symptoms ("what's broken") and keeps cause-oriented signals for debugging `[MT-1]`.
- It warns against means: "If you run a web service with an average latency of 100 ms at 1,000 requests per second, 1% of requests might easily take 5 seconds." It recommends latency histograms with roughly exponential buckets `[MT-1]`.
- It also says to delete signals that are "collected, but not exposed in any prebaked dashboard nor used by any alert" `[MT-1]`.
- For review, this gives a rule: a removed metric is harmless only if nothing reads it. A review must find out what reads it before deciding. [INFERENCE]

**F2. Every failure should move a counter, next to a total.**
Prometheus's instrumentation guide says:
- "Every time there is a failure, a counter should be incremented";
- "you should generally have some other metric representing the total number of attempts. This makes the failure ratio easy to calculate";
- "for every line of logging code you should also have a counter that is incremented" `[MT-8]`;
- export 0 up front for series that may appear later, because "time series that are not present until something happens are difficult to deal with" `[MT-8]`.

This is exactly the good/total SLI shape the SRE workbook recommends `[MT-3]`. arbiter already asks for it: A2 checklist item 6 and A8 item 7 flag a "new failure mode with no log, metric or returned error/alert". The example `py-error-path-counter/` shows a fail-before, pass-after test for it. The test asserts that the `gateway` failure branch moves `refund_failures_total` by exactly 1, and that the success branch does not.

**F3. Names, units and labels are a contract.** Prometheus's naming page says a metric name:
- "MUST refer to a single unit";
- "SHOULD use base units (e.g. seconds, bytes …)";
- "SHOULD have a suffix describing the unit, in plural form", with `_total` on counters `[MT-7]`.

On labels: "every unique combination of key-value label pairs represents a new time series … Do not use labels to store dimensions with high cardinality … such as user IDs, email addresses, or other unbounded sets of values" `[MT-7]`. The instrumentation page gives a number: "try to keep the cardinality of your metrics below 10, and for metrics that exceed that, aim to limit them to a handful across your whole system", and look for other solutions above 100 `[MT-8]`.

OpenTelemetry's HTTP conventions make the same point for the route attribute. `http.route` "MUST be low-cardinality", with dynamic segments as placeholders (`/users/:userID?`) `[MT-12]`. In OpenTelemetry the unit is metadata, so a name "SHOULD NOT include the units" `[MT-13]`. Prometheus style and OTel style therefore name the same quantity differently. [INFERENCE] A change of exporter or SDK can rename every metric at once.

The examples show machine checks for both rules:
- `go-promlint/`: Go's `testutil.GatherAndLint` reports `use base unit "seconds" instead of "milliseconds"` and `counter metrics should have "_total" suffix`.
- `ts-label-cardinality/`: a `node:test` test counts series after 1,000 distinct users. It gets `1001 series > 10` with the raw URL as label, and 2 series with the route template.

**F4. A renamed metric fails silently, and only checks against live data catch it.**
- Cloudflare's pint post describes the failure mode. Metrics get renamed or relabelled, both in-house and in upstream exporters, and "our alerting rules wouldn't be updated after such a change" `[MT-16]`.
- Prometheus returns an empty result, not an error, so "there's no distinction between 'all systems are operational' and 'you've made a typo in your query'" `[MT-16]`.
- Prometheus rule unit tests "work on mocked data", so they are "mostly useful to validate the logic of a query. Unit testing won't tell us if … a metric we rely on suddenly disappeared" `[MT-16]`.
- pint's `promql/series` check takes each metric selector in a rule and asks a live Prometheus whether it has any series, reporting why not `[MT-15]`. In the example it classed the missing metric as `Bug` severity and exited 1, so it can serve as a gate.
- Evidence size: one company's account. No measured rate of such breakage was found (§1).

**F5. Alert logic is code and needs a test of its own.**
- The SRE workbook works through six alerting designs. It recommends approach 6, **multiwindow, multi-burn-rate**: page when burn rate exceeds 14.4 over both 1 h and 5 m (2% of a 30-day budget), or 6 over 6 h and 30 m (5%). Open a ticket at 10% over 3 days `[MT-4]`.
- The short window is 1/12 of the long one. In the workbook's own example it stops the page 5 minutes after errors stop, not 60 `[MT-4]`.
- These rules are easy to get wrong in ways a syntax check passes. The example `promtool-burn-rate/` divides `sum by (job)` by a bare `sum`. The label sets do not match, so the division returns nothing.
  - `promtool check rules` reports `SUCCESS`.
  - `promtool test rules` with 2% errors for 2 h reports `FAILED … got:[]`.
  - The fixed rule is firing at the 90 m check and stays silent at a 0.1% error rate (burn rate 1).
- Prometheus documents this `test rules` format (`input_series`, `alert_rule_test`, `exp_alerts`) as its unit-test facility `[MT-9]`.
- The OXN paper makes the same argument: alerts "often cover uncommon faults, so the code is rarely executed and therefore rarely checked" `[MT-24]`. Its abstract gives no measured result.

**F6. Error-budget policies make metrics a release gate, but only at runtime.**
- The example policy in `[MT-5]` says: if the service has used more than its error budget over the past four weeks, "we will halt all changes and releases other than P0 issues or security fixes until the service is back within its SLO".
- A single incident that takes more than 20% of the budget requires a postmortem with at least one P0 action `[MT-5]`.
- The same appendix gives the reason: "Changes are a major source of instability, representing roughly 70% of our outages" `[MT-5]`. That is the same source as A8's S18 citation.
- An error budget becomes a decision tool only after the organisation formally commits to it in a policy. Without one, "SLO compliance will simply be another KPI" `[MT-3]`.
- Canarying compares a small population on the new release against the rest, on chosen metrics `[MT-6]`.
- Argo Rollouts automates this with an `AnalysisTemplate`: a Prometheus query, a `successCondition` (for example `result[0] >= 0.95` on the non-5xx ratio) and a `failureLimit` `[MT-21]`.
- arbiter reviews a diff before merge and has no production data. So the gate itself is outside arbiter. What review can check is that the gate's inputs still exist: the SLI metrics and the analysis queries. [INFERENCE]

**F7. Telemetry stability is spelled out for OpenTelemetry, not for application code.**
- OpenTelemetry's telemetry-stability spec treats added attributes as "additive, non-breaking changes" `[MT-14]`.
- Stable instrumentations it authors "MUST NOT change" telemetry not described by its conventions `[MT-14]`.
- Unstable instrumentations may change span or metric names "without any restrictions" `[MT-14]`.
- Weaver turns this into tooling `[MT-17]`:
  - `weaver registry check` validates a semantic-convention registry;
  - `weaver registry diff` compares two versions of one;
  - live-check validates emitted telemetry against the schema, with CI actions that "optionally fail on severity".
- No source found states such a rule for a normal application's own metrics. The practical rule is the one from F4: a metric is part of the API of everything that queries it. [INFERENCE]

**F8. LLMs are being used on alert rules, with measured but partial acceptance.**
- AlertGuardian (one company's deployment) reports a 94.8% alert reduction ratio and 90.5% diagnosis accuracy on four datasets from Company-X's services `[MT-25]`.
- It also "improves 1,174 alert rules, with 375 accepted by SREs (32% acceptance rate)" `[MT-25]`.
- That is a post-merge operations setting, not code review. It is the only measured number found here on LLMs editing alert rules.

## 4. Tools and current practice

GitHub metadata as of 2026-12-12.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Prometheus `promtool` | rules (PromQL), any app language | `check rules` (syntax), `test rules` (alert unit tests on synthetic series), `check metrics` (lint exposition text) | 68,445 stars; v3.17.0 2026-12-11; Prometheus / CNCF. Example used 3.5.0 | `[MT-9]` |
| pint | rules (PromQL) | Rule linter. `promql/series` asks a live Prometheus whether each queried metric exists; also runs in CI | 1,065 stars; v0.90.0 2026-11-11; Cloudflare | `[MT-15]` `[MT-16]` |
| client_golang `testutil` | Go | `GatherAndLint` (naming lint), `CollectAndCount`, `GatherAndCompare` in unit tests | 6,054 stars; v1.25.0 2026-10-08; Prometheus | `[MT-22]` |
| prometheus-client | Python | Instrumentation. `REGISTRY.get_sample_value` reads a sample in tests | 4,387 stars; v0.26.0 2026-07-24; Prometheus | `[MT-22]` |
| prom-client (`prometheus/client_js`) | TypeScript, JS | Instrumentation. `registry.getMetricsAsJSON()` lists series in tests | 3,508 stars; repo release v0.16.1 2026-08-27; npm `prom-client` 15.1.3 used; Prometheus | `[MT-23]` |
| OpenTelemetry Weaver | any (schema) | Semantic-convention registry check and diff, and live-check of emitted telemetry in CI | 554 stars; v0.29.0 2026-12-03; OpenTelemetry | `[MT-17]` |
| Sloth | SLO spec → Prometheus rules | Generates SLI recording rules and multiwindow multi-burn-rate alerts from a short SLO spec | 2,585 stars; v0.16.0 2026-04-04; slok | `[MT-18]` |
| Pyrra | SLO spec → Prometheus rules, UI | Generates recording rules and "4 Multi Burn Rate Alerts"; UI sorted by remaining budget | 1,580 stars; v0.10.2 2026-09-18; prometheus-community | `[MT-19]` |
| OpenSLO | YAML spec (context, language-agnostic) | Vendor-neutral SLO definition format | 1,552 stars; no GitHub release; OpenSLO | `[MT-20]` |
| Argo Rollouts | Kubernetes (context, language-agnostic; release gating, see F6) | Progressive delivery. `AnalysisTemplate` gates each step on a Prometheus query | 3,645 stars; v1.11.0 2026-12-09; Argo / CNCF | `[MT-21]` |

Current practice in the owner's repos (grep, 2026-12-12):
- remembrance uses OpenTelemetry for traces (`go.mod`: `otelgin`, `otelmongo`, `otlptracegrpc`).
- It ships Grafana dashboards under `configs/grafana/provisioning/dashboards`, whose `expr` fields query metrics by name, for example `rabbitmq_global_messages_delivered_total`.
- `configs/` has no Prometheus alert or recording rules.
- So today a renamed metric there would blank a dashboard, not silence an alert.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Name the SLI a feature affects (good/total), the metrics it adds or renames, and any alert or dashboard that reads them `[MT-3]` `[MT-8]` | devrem planner and architect: a "Signals" line in the issue template (proposed, P5) | None. `devrem/skills/planner/references/issue-template.md` has acceptance criteria only; `devrem/agents/architect.md` asks for observable criteria, not signals |
| Design review | Is the SLI symptom-based and user-visible? Is the page multiwindow burn-rate, not a raw threshold or `for:` `[MT-1]` `[MT-4]`? | Fresh design review (T-49 decisions-aware review, T-50 spec drift) when a spec names SLOs | None |
| Implement | Instrument with the library's types; base units and `_total` `[MT-7]`; bounded labels `[MT-8]` `[MT-12]`; a counter beside each new failure log `[MT-8]` | devrem go/rust engineers; language rulebooks (`skills/*-review`) | None explicit. A2/A8 find omissions after the fact |
| Code review | (a) New failure path with no counter. (b) Removed or renamed metric still queried by rules or dashboards. (c) Unbounded label values. (d) Naming lint. (e) Changed alert rules without a `promtool test rules` case | A2 (errors, observability), A8 (ops, observability); proof agent with E1 (pint/promtool/promlint, name diff) and E4 (fail-before test) | A2 item 6 and A8 item 7 (`skills/arbiter-review/references/agents/A2.md`, `A8.md`) cover (a). A8 item 3 covers renamed env vars and ports, not metrics. `docs/methodology.md` accepts only E4 for `observability` |
| Test | The failure-branch test asserts the failure counter moved (oracle side-effect); alert rules get `promtool test rules` with a firing and a quiet case `[MT-9]` | e2e-design (oracle), e2e-judge (grades the oracle), devrem test-engineer | `skills/e2e-design/SKILL.md` rule 9 already allows "a log line, span or metric that only that branch emits" as proof of reachability; it is not part of the oracle |
| Release | Error-budget policy halts releases when the budget is spent `[MT-5]`; canary analysis gates each step on SLI queries `[MT-6]` `[MT-21]` | Not arbiter (no production data). devrem release-engineer could read a budget status if a repo ever publishes one; T-64 owns canary design | None. `devrem/agents/release-engineer.md` runs the local gate, opens the PR and cuts semver releases; it reads no SLO or budget status |
| Operate | Burn-rate pages and tickets `[MT-4]`; pint as a sidecar on live servers `[MT-16]`; Weaver live-check of emitted telemetry `[MT-17]` | Outside arbiter's review. For devrem's own repos, remembrance's Grafana stack | remembrance `configs/grafana/provisioning/dashboards` (dashboards only, no rules) |

## 6. Relation to the other booked topics

- **T-61 Observability and traces.** The closest neighbour.
  - Metrics count; traces explain one request. The golden signals can be derived from spans as well as counters. [INFERENCE]
  - Weaver `[MT-17]` validates both, so it is a candidate shared tool.
  - T-61 owns runtime traces for conformance; this topic owns names, labels and SLO alerts.
- **T-64 Canary releases.** Depends on this topic: a canary gate is only as good as its SLI query `[MT-6]` `[MT-21]`. This file stops at "the gate's inputs must exist"; T-64 owns the rollout policy.
- **T-63 Feature flags.** Complements this topic. A burn-rate page is the usual trigger for a kill switch. [INFERENCE]
- **T-54 Contract tests.** The same idea applied to a different consumer. A metric name and its labels form an interface consumed by rules and dashboards (F4). The `promql/series` check is a consumer-side contract check against live data.
- **T-51 Golden tests.** The name diff in `py-renamed-metric/names-*.out` is a golden snapshot of the exposed metric names. T-51's rule on approved-but-wrong goldens applies to it.
- **T-55 Mutation testing.** Deleting a `FAILED.inc()` line is a natural mutant. A test that survives it does not check the failure counter (F2). [INFERENCE]
- **T-59 Assertions and invariants.** Runtime invariant checks can feed an error counter instead of crashing. [INFERENCE]
- **T-60 Deterministic simulation.** Could replay fault schedules against burn-rate rules. Not examined.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| TBD-1 | A8 checklist: a metric the change removes or renames, or whose labels it changes, that a rule, dashboard or SLO file in the repo still queries by its old name, is a finding (axis `observability`) | proposed | `[MT-16]` (practitioner account, one company), `[MT-15]`; example `py-renamed-metric/` (1 seeded defect caught by pint and by a name diff) | `skills/arbiter-review/references/agents/A8.md` item 8; proof hint "E1: `grep -rn <old name>` over `*.yml`, `*.json`, `*.libsonnet` returns a hit; base-vs-head name diff" | Cheapest decider: add `py-renamed-metric` as a seeded case (Python and a TS twin) and run A8 on it, three runs per model; adopt if A8 flags it in at least 2 of 3 |
| TBD-2 | Accept E1 for the `observability` axis when the fact is a tool run: pint `promql/series` Bug, `promtool test rules` failure, `GatherAndLint` problem, or a base-vs-head metric-name diff joined with a grep hit | proposed | `[MT-9]` `[MT-15]` `[MT-22]`; four examples here give tool output that is deterministic and replayable (size: 4 seeded defects, 0 false positives seen) | `docs/methodology.md` rung table (`observability`: E4 → E1 E4); proof agent brief `P.md` | Cheapest decider: rerun the four examples through the proof agent's sandbox; adopt if each gives an exec record with the failing tool exit and the fixed run passes |
| TBD-3 | Cardinality check: a label value taken from unbounded input (raw path, user or tenant id, email, request id) is an `observability` (or `performance`) finding, proven by a test that counts series after N distinct inputs | proposed | `[MT-7]` `[MT-8]` (guideline: below 10, look elsewhere above 100), `[MT-12]` (`http.route` MUST be low-cardinality); example `ts-label-cardinality/` (1001 vs 2 series) | A8 checklist item; ts-review/python-review rulebook entries for prom-client, prometheus-client and OTel attributes | Cheapest decider: grep 20 SWR-Bench PRs for `labels(` / `inc({` / `attributes=` with a request-derived value; if there are none, park as rulebook-only |
| TBD-4 | e2e-design oracle: when a change adds a failure mode, the unhappy-path test's side-effect oracle includes the failure counter moving by exactly 1, and the success path not moving it | proposed | `[MT-8]` (counter per failure, total beside it), `[MT-3]` (good/total SLI); example `py-error-path-counter/` | `skills/e2e-design/SKILL.md` rule 9 and oracle section; `skills/e2e-judge` grades it | Cheapest decider: apply it to one remembrance issue that adds an external call; e2e-judge checks whether the oracle without the counter misses a removed `inc()` mutant (T-55) |
| TBD-5 | Planner and architect: the issue template gets an optional "Signals" line naming the SLI affected, metrics added, renamed or removed, and the rules or dashboards that read them; forge review checks the diff against it | proposed | `[MT-3]` (SLI as good/total, error-budget policy needs commitment), `[MT-1]`; no measured evidence (size: none) | `devrem/skills/planner/references/issue-template.md`, `devrem/agents/architect.md`, T-49 decisions-aware review | Cheapest decider: fill the line by hand on the next three remembrance issues that touch request paths; keep it if it named a metric or dashboard that review then used |
| TBD-6 | Tool gate: when a diff touches Prometheus rule files, run `promtool check rules` and any `promtool test rules` files in the repo (from the cache, like `everystate`); a changed alert with no test case is a should-fix `tests` finding | proposed | `[MT-9]`; example `promtool-burn-rate/` (syntax check passed, unit test caught the bug) | `arbiter/tools.py` `EPHEMERAL` and detection; A8 | Cheapest decider: count repos among arbiter's eval sets with `*.rules.yml` or `alert:` YAML; if fewer than 2, park until one exists (remembrance has none today) |

Not proposed: error-budget release gates inside arbiter. arbiter has no production data, and `[MT-5]` places the decision with the service's owners. T-64 is the place for rollout gates.

## 8. Risks and open questions

- **Evidence is thin on frequency.** No study measures how often a renamed metric breaks an alert. The case rests on one company's account `[MT-16]` plus the logic of empty query results. TBD-1 and TBD-2 should be decided by the seeded-case experiment, not by this file.
- **Name extraction across files.**
  - A grep for the old name misses names built by string concatenation, which Prometheus advises against `[MT-8]`.
  - It also misses names an exporter or SDK changes, such as OTel to Prometheus suffixes. [INFERENCE]
  - pint needs a live Prometheus. The sandbox example used Docker host networking, which arbiter's sandbox may not allow. [INFERENCE]
- **Rules and dashboards often live in another repo.** In that case a diff-only review cannot see the consumer. The finding needs a cross-repo index or stays a question to the author. [INFERENCE]
- **Prometheus and OTel naming conflict** (`_seconds` in the name, versus the unit as metadata) `[MT-7]` `[MT-13]`. A lint rule must know which convention the repo follows, or it will report false positives. [INFERENCE]
- **Cardinality limits are guidelines, not hard limits** ("below 10", "over 100" `[MT-8]`). A test bound of 10 suits a single service but not a shared exporter.
- **Open question for the owner.** Should remembrance's Grafana dashboards count as consumers for TBD-1, so that a blanked panel counts the same as a silenced alert?

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| MT-1 | Site Reliability Engineering, ch. 6 "Monitoring Distributed Systems" | Rob Ewaschuk, ed. Betsy Beyer / Google | 2016 | https://sre.google/sre-book/monitoring-distributed-systems/ | full |
| MT-2 | Site Reliability Engineering, ch. 4 "Service Level Objectives" | Google | 2016 | https://sre.google/sre-book/service-level-objectives/ | docs page (SLI/SLO/SLA and error-budget passages) |
| MT-3 | The Site Reliability Workbook, ch. 2 "Implementing SLOs" | Google | 2018 | https://sre.google/workbook/implementing-slos/ | docs page (SLI ratio and error-budget passages) |
| MT-4 | The Site Reliability Workbook, ch. 5 "Alerting on SLOs" | Steven Thurgood et al. / Google | 2018 | https://sre.google/workbook/alerting-on-slos/ | full through approach 6; low-traffic section not read |
| MT-5 | The Site Reliability Workbook, appendix B "Example Error Budget Policy" | Google | 2018 | https://sre.google/workbook/error-budget-policy/ | full |
| MT-6 | The Site Reliability Workbook, ch. 16 "Canarying Releases" | Google | 2018 | https://sre.google/workbook/canarying-releases/ | docs page (opening and metric-selection passages) |
| MT-7 | Metric and label naming | Prometheus Authors | fetched 2026-12-12 | https://prometheus.io/docs/practices/naming/ | full |
| MT-8 | Instrumentation | Prometheus Authors | fetched 2026-12-12 | https://prometheus.io/docs/practices/instrumentation/ | full |
| MT-9 | Unit testing for rules | Prometheus Authors | fetched 2026-12-12 | https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/ | docs page; used in `promtool-burn-rate/` |
| MT-10 | The RED Method: How to Instrument Your Services | Julie Dam (reporting Tom Wilkie) / Grafana Labs | 2018-08-03 as shown on the page; the URL path says 2018/08/02 (likely a time-zone difference, [INFERENCE]) | https://grafana.com/blog/2018/08/02/the-red-method-how-to-instrument-your-services/ | second-hand (blog report of a talk) |
| MT-11 | The USE Method | Brendan Gregg | fetched 2026-12-12 | https://www.brendangregg.com/usemethod.html | docs page (summary and definitions) |
| MT-12 | Semantic conventions for HTTP metrics | OpenTelemetry | semconv 1.45.0, fetched 2026-12-12 | https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | docs page (`http.route` attribute) |
| MT-13 | Metrics semantic conventions (general) | OpenTelemetry | semconv 1.45.0, fetched 2026-12-12 | https://opentelemetry.io/docs/specs/semconv/general/metrics/ | docs page (naming and units) |
| MT-14 | Telemetry stability | OpenTelemetry | fetched 2026-12-12 | https://opentelemetry.io/docs/specs/otel/telemetry-stability/ | docs page |
| MT-15 | pint: `promql/series` check; README | Cloudflare | v0.90.0, 2026-11-11 | https://cloudflare.github.io/pint/checks/promql/series.html ; https://github.com/cloudflare/pint | docs page, README; used in `py-renamed-metric/` |
| MT-16 | Monitoring our monitoring: how we validate our Prometheus alert rules | Lukasz Mierzwa / Cloudflare | 2022-05-19 | https://blog.cloudflare.com/monitoring-our-monitoring | full |
| MT-17 | OpenTelemetry Weaver README | OpenTelemetry | v0.29.0, 2026-12-03 | https://github.com/open-telemetry/weaver | README |
| MT-18 | Sloth README | slok | v0.16.0, 2026-04-04 | https://github.com/slok/sloth | README |
| MT-19 | Pyrra README | prometheus-community | v0.10.2, 2026-09-18 | https://github.com/pyrra-dev/pyrra | README |
| MT-20 | OpenSLO README | OpenSLO | fetched 2026-12-12 | https://github.com/OpenSLO/OpenSLO | README |
| MT-21 | Argo Rollouts: Analysis & Progressive Delivery | Argo Project | stable docs, fetched 2026-12-12 | https://argo-rollouts.readthedocs.io/en/stable/features/analysis/ | docs page (AnalysisTemplate example) |
| MT-22 | Prometheus client libraries: client_golang `prometheus/testutil`; client_python | Prometheus | client_golang v1.25.0; client_python v0.26.0 | https://github.com/prometheus/client_golang ; https://github.com/prometheus/client_python | README and package API, used in `go-promlint/`, `py-*` |
| MT-23 | prom-client README (now `prometheus/client_js`) | Prometheus (formerly siimon) | npm 15.1.3 | https://github.com/prometheus/client_js | README; used in `ts-label-cardinality/` |
| MT-24 | Validating Alerts in Cloud-Native Observability (arXiv:2510.23970) | Borges, Legler, Di Benedetto | 2025-10-28 | https://arxiv.org/abs/2510.23970 | abstract |
| MT-25 | AlertGuardian: Intelligent Alert Life-Cycle Management for Large-scale Cloud Systems (arXiv:2601.14912) | Yu, Mai, Wang, Li, Chen, Pan et al. | 2026-01-21 | https://arxiv.org/abs/2601.14912 | abstract |
