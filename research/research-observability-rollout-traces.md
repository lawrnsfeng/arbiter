# Observability and rollout with traces: can traces be review evidence, and can a TypeScript test run's traces feed the state gate's conformance check?

Date: 2026-12-12. Keys: `[OB-n]`. Ledger: T-61. Issue: #16.

Short answer. Yes, a TypeScript test run can feed `everystate conform` today if something records the model's
variables around each method call. OpenTelemetry (OTel) can carry that record: a span is one call, its attributes hold
the state, and its status marks a refused call. Example 2 (run b) shows arbiter's unchanged `statecheck.conform` catching an
unfaithful model from OTel spans. But OTel adds nothing the check needs. OTel's zero-code instrumentation does not
instrument application code `[OB-2]`, so arbiter would have to inject the wrapper itself. Node's built-in
`diagnostics_channel.tracingChannel` records the same trace with no dependency (example 4). The examples also exposed
two gaps in today's gate, for Python as well as TypeScript (§3.3).

## 1. Scope and reading depth

| Keys | What | Depth |
|---|---|---|
| `[OB-1]` `[OB-2]` `[OB-3]` | OTel docs: traces concept; instrumentation and zero-code pages; semantic conventions "Recording errors" | docs page, full |
| `[OB-4]` | OTel docs: sampling concept | docs page, first ~80 lines (terminology, when to sample) |
| `[OB-5]` | opentelemetry-js: `InMemorySpanExporter` source, SDK `Tracer.startActiveSpan`, `doc/tracing.md` (through Context7), GitHub metadata | source snippets |
| `[OB-6]` | opentelemetry-python SDK 1.46.1 | used in example 5; docs not read; GitHub metadata |
| `[OB-7]` `[OB-8]` | Tracetest docs (welcome page, "What is trace-based testing"); kubeshop/tracetest GitHub metadata | docs page, full; metadata |
| `[OB-9]` | Google SRE book ch. 6, "Monitoring Distributed Systems" | full |
| `[OB-10]` | Google SRE workbook ch. 16, "Canarying Releases" | full up to "Related Concepts" (300 of 352 lines) |
| `[OB-11]` `[OB-12]` | Honeycomb blog: Majors 2020 (observability-driven development); Kerr 2023 ("What ODD is not") | full |
| `[OB-13]` `[OB-14]` `[OB-15]` | arXiv: trace validation against TLA+; CCF smart casual verification; MongoDB eXtreme modelling (= `[SV-9]`) | abstract |
| `[OB-16]` | everystate 0.4.6 `conform -h` (local binary `~/.cache/arbiter/bin/everystate`) | full |
| `[OB-17]` | Node.js v26.15.0 docs, Diagnostics Channel (TracingChannel sections) | docs page, relevant sections |
| `[OB-18]` `[OB-19]` | Argo Rollouts "Analysis & Progressive Delivery"; Flagger "Metrics Analysis" | docs page, first 300 / 60 lines |
| `[OB-20]` `[OB-21]` | opentelemetry-go, opentelemetry-rust | GitHub metadata only |

Arbiter code read: `arbiter/statecheck.py` (`conform`, `observe_spec`, `clean_traces`, `lcov_lines`, `render_tla`),
`arbiter/covplugin.py`, `arbiter/pipeline.py` (`_conform`, `state`), agent briefs A2, A8, `skills/e2e-design`.
Every source was reachable.

## 2. What it is

**Observability** means the running code tells you what it is doing. Three kinds of signal exist: traces, metrics and
logs `[OB-2]`. This file is mostly about traces.

**A trace** is the path of one request. It is made of **spans**. A span is one unit of work. It has a name, a start
and an end time, **attributes** (key-value pairs), **events** (timestamped notes) and a **status** `[OB-1]`. The OTel
docs call spans "a collection of structured logs with context, correlation, hierarchy" `[OB-1]`. An **exporter**
sends finished spans somewhere. For tests, opentelemetry-js ships `InMemorySpanExporter`, "can be used for testing
purposes", which keeps spans in a list you read with `getFinishedSpans()` `[OB-5]`.

**Trace-based testing** asserts on spans, not only on the return value. Tracetest defines it as "deep integration or
system tests by utilizing the rich data contained in a distributed system trace" `[OB-7]`. In a unit test you get the
same effect with the in-memory exporter (example 5).

**Conformance (trace checking)** asks a different question: is this recorded run one of the behaviours the model
allows? arbiter already does this for Python (ledger T-46). The pytest plugin `covplugin.py` records, for each
watched object, a list of observations `{"action"?: name, "state": {var: value}}`. Then `statecheck.conform` runs
`everystate conform` on each list. everystate's exit codes are: 0 the trace conforms, 20 it does not, 12 "the
recorded behaviour violates an invariant", 22 no verdict `[OB-16]`. Only 20 and 12 appear in the examples; the meaning of 22 comes from `-h` alone. TypeScript targets get "not observable" today,
because no TS recorder exists (T-48).

**Progressive rollout** means you ship a change to a small slice of production first. You compare that slice, the
**canary**, with the rest, the **control**. Then you proceed or roll back `[OB-10]`.

**What traces cannot see.** They show only the paths that ran. A test suite that never calls `refund()` on a shipped
order produces no trace of it (example 2, run a). Production traces are usually **sampled**: only some traces are kept and
exported `[OB-4]`. So a production trace may miss steps.

**Smallest example** (`research/examples/observability-rollout-traces/ts-conform/`). `test/otel-trace.ts` wraps
`Order.pay/ship/refund` in OTel spans. Each span gets the attributes `state.before.paid`, `state.after.shipped`, and
so on. A call that throws gets status `ERROR`. One span from `traces-buggy.spans.json`:

```json
{"name": "Order.ship", "status": {"code": 2, "message": "unpaid"},
 "attributes": {"arbiter.object": 2, "arbiter.action": "ship",
   "state.before.paid": "false", "state.before.shipped": "false",
   "state.after.paid": "false", "state.after.shipped": "false"}, "events": ["exception"]}
```

`dump()` groups the spans by object and turns them into covplugin's observation lists. arbiter's own `conform` then
checks them (§3.2).

## 3. Findings

### 3.1 What review should require of a new code path

**Ask "how will I know when this isn't working?"** Majors makes this a merge condition: "Just as you wouldn't accept
a pull-request without tests, you should never accept a pull-request unless you can answer the question, 'how will I
know when this isn't working?'" `[OB-11]`. Kerr argues against letting observability drive design. She still advises
adding attributes and spans during development and checking them in production after release `[OB-12]`. arbiter
already asks this question twice: A2 checklist item 6 and A8 checklist item 7 ("a new failure mode … with no log,
metric or alert"). e2e-design step 9 also lets a test prove it reached an unhappy branch through "a log line, span or
metric that only that branch emits".

**OTel gives a checkable rule for what "visible" means.** The "Recording errors" convention says the following
`[OB-3]`:
- the span status "MUST be left unset if the instrumented operation has ended without any errors";
- on error, instrumentation "SHOULD set the span status code to `Error`" and "SHOULD set the `error.type` attribute";
- "Errors that were retried or handled … SHOULD NOT be recorded";
- an exception should be recorded only once.

The page is marked "Status: Development" `[OB-3]`. Treat it as a strong convention, not a stable standard.

**The proof can be cheap and fits arbiter's rung.** arbiter ranks proof by rungs E1-E9; for the `observability` axis it accepts only E4, a repro test that fails before the change and passes after
(`docs/methodology.md`). Example 5 is exactly such a test. A new `except GatewayError:
return None` branch leaves the `payments.charge` span `UNSET`. A pytest test with `InMemorySpanExporter` fails on the
change (`assert <StatusCode.UNSET: 0> == <StatusCode.ERROR: 2>`) and passes after the fix (`2 passed`) (Python 3.13.15,
opentelemetry-sdk 1.46.1). This catch has a limit. It works only where the repo already creates a span for the
operation. Where there is no span, the finding is "no log, metric or span", and the oracle has to be a log or metric
assertion [INFERENCE].

**Keep signals few and tied to symptoms.** The SRE book names four golden signals: latency, traffic, errors and
saturation `[OB-9]`. It says paging rules should be simple and alerts actionable. Signals "collected, but not exposed
in any prebaked dashboard nor used by any alert, are candidates for removal" `[OB-9]`. For review, that argues
against a blanket "add a span everywhere" rule. A new failure path needs one visible error signal. It does not need
new telemetry on every line [INFERENCE].

### 3.2 Traces as conformance evidence for TypeScript (the T-48 gap)

**The format already fits.** One OTel span per action call maps onto one covplugin observation:
- span name → action;
- `state.after.*` attributes → `state`;
- status `ERROR` → no action label, the same rule covplugin applies to a call that raised.

Example 1 records the spans on the seeded case 08 class (`eval/seeded/ts/08-refund-after-ship`). Node v24.19.0, OTel
API 1.9.1 and sdk-trace-base 2.12.1 record the spans. arbiter's unchanged `statecheck.clean_traces` and
`statecheck.conform` (everystate 0.4.6) check them in example 2. Example 2, runs a-d, verbatim from `check.out`:

| Run | Code | Tests | Model | `conform` | `enumerate_` |
|---|---|---|---|---|---|
| a | buggy (`refund` unguarded) | the 3 seeded tests | optimistic: `refund` guarded by `shipped = false` | `conforms (3 traces)` | none |
| b | buggy | + one lifecycle test that refunds a shipped order | optimistic | `fails: Order trace 4: {"action": "refund", "state": {"paid": "false", "shipped": "true"}}` | none |
| c | buggy | + lifecycle test | faithful: `refund` unguarded | `error: exit 12` | `ShippedPaid: pay -> ship -> refund` |
| d | fixed (`refund` throws when shipped) | + lifecycle test | guarded | `conforms (4 traces)` | none |

All tests pass in every run (`test-*.out`). The defect is invisible to the tests themselves.

- Row b is the reason T-46 exists. A model that wrongly assumes a guard hides the bug (no violation), and the recorded
  run exposes it.
- Row d is the passing run after the fix.
- Cirstea et al. report the same pattern on real programs: their trace validation found "discrepancies between the
  specifications and the implementations in all cases" `[OB-13]`.

**The recorder, not OTel, is the work.** OTel's zero-code instrumentation covers libraries: "requests and responses,
database calls, message queue calls … Your application's code, however, is not typically instrumented" `[OB-2]`.
Values like `this.paid` reach a span only when code puts them there. Example 1 needs a wrapper that the test installs,
and the wrapper alone does all the work that matters. Example 4 shows the same observation list
(`pay → ship → refund`, final `paid=false, shipped=true`) recorded by Node's built-in `diagnostics_channel.tracingChannel`
with zero npm packages. The Node docs mark the `TracingChannel` class "Stability: 2 - Stable" (v26.15.0 docs)
`[OB-17]`. It also ran on Node v24.19.0 in example 4; the v24 stability label was not checked.

So arbiter should not use OTel as the transport for its own conformance check. It would add two npm packages into the
reviewed project's sandbox and buy no information over a stdlib recorder [INFERENCE]. This matches arbiter's
"stdlib-only" rule (A-02) and the cache-venv pattern of T-48. OTel spans remain useful as *input* when a repo already
emits state as span attributes. The mapping above is 16 lines (`dump()` in `otel-trace.ts`, counted with braces).

**What a TS recorder must handle** [INFERENCE: design, from covplugin's existing cases]:
- Map each observed object to one run. Example 1 uses a `WeakMap` id; covplugin uses `id()` plus `weakref.finalize`.
- Let the gate allow `observe` on TS targets. Today `validate_extraction` rejects it: "observe is Python-only; omit it
  for TypeScript targets". That needs a TS `observe` grammar (`this.` chains, `.length`, `=== null`) and a small
  interpreter, never `eval`, because the expressions come from a model reading untrusted code.
- Async methods. A span or tracing-channel context brackets the whole promise (`tracePromise` has `asyncStart` and
  `asyncEnd` events `[OB-17]`). A model that splits an action at an `await` ("check" then "commit") needs a step at
  the boundary, which a method wrapper does not see.
- Installation without editing tests. This means a preload (`node --import`) or a module hook. It also has to work
  under vitest and jest workers. None of this was tested here.

**Conformance only covers what ran.** Run a passes with a wrong model, because no seeded test calls `refund()` on a
shipped order. The MongoDB study found trace checking "impractical" against a highly abstract spec of the server, while
generating test cases from the model "was highly successful" for Realm Sync `[OB-15]`. CCF made trace validation work
by binding the TLA+ spec to the C++ implementation and running it in CI, where it found "six subtle bugs" `[OB-14]`.
Cirstea et al. let traces "only contain updates to specification variables", and developers may trace only some
variables `[OB-13]`. That matches arbiter's per-variable `observe`.

### 3.3 Two gaps in today's gate found by the examples

**Gap 1: exit 12 is reported as an error.** In run c the faithful model meets the buggy trace. everystate answers exit
12: `{"status":"invariant","name":"Inv_ShippedPaid","message":"Invariant Inv_ShippedPaid is violated by the recorded
behaviour at line 4."}` (`es-raw.out`). That message means a real test run reached the forbidden state. This is
stronger evidence than enumeration, because the call sequence already ran against the code. But `statecheck.conform`
returns `error: exit 12`. `pipeline._conform` only repairs on `fails:`, so the string lands in the report's
conformance column and is not attached to the ShippedPaid candidate. The code path is language-neutral, so Python
targets have the same gap. This was traced in code and not run through the pipeline [INFERENCE for the pipeline part].

**Gap 2: an action's guard can go untested.** Run a passes coverage: `refund`'s line runs in "refund after pay", so
`needed_lines` is satisfied. Yet no trace ever calls `refund` with `shipped = true`. The guard question the model
answers ("can refund happen after ship?") was never put to the code. The traces already show this. A check that each
guarded action is seen at least once in a state where its guard is false would have flagged the missing test
[INFERENCE].

### 3.4 Progressive rollout tied to trace and error signals

**Canarying is an A/B evaluation.** The SRE workbook defines canarying as "a partial and time-limited deployment of a
change in a service and its evaluation" `[OB-10]`. It reports that "a majority of incidents are triggered by binary or
configuration pushes" (Google's experience) `[OB-10]`. Its worked example: a candidate failing 20% of requests,
canaried to 5% of traffic, raises the overall error rate to only 1%. So the comparison must split metrics by
population, canary against control `[OB-10]`. The workbook further advises:
- use SLIs (service-level indicators: measured numbers such as error rate or latency) as canary metrics, "perhaps no more than a dozen";
- avoid before/after comparisons;
- keep metric intervals no longer than the canary.

**Tools turn this into threshold queries.**
- Argo Rollouts runs an `AnalysisTemplate`. In its example, if the success rate is below 95% for three measurements,
  the analysis fails, the canary weight goes back to zero and the Rollout is marked `Degraded` `[OB-18]`.
- Flagger has two built-in checks, request success rate and request duration. Its example sets a minimum success rate
  of 99% and a maximum P99 duration of 500 ms. A drop triggers an automatic rollback `[OB-19]`.

Both read metrics, such as Prometheus queries over mesh request counts, not traces `[OB-18]` `[OB-19]`. Traces enter
rollout mainly through the error status and `error.type` that the "Recording errors" convention asks span and metric
to share `[OB-3]`.

**Where arbiter fits.** arbiter reviews a diff before merge, so it cannot watch a canary. It can check that a change
is *ready* to be canaried. A8 already covers flags, deploy order and invisible failure modes. The rollout machinery
itself belongs to T-62 (metrics), T-63 (feature flags) and T-64 (canary releases) [INFERENCE].

**Tracetest is not a candidate dependency.** The kubeshop/tracetest repo was last pushed 2025-06-03 and its latest
release is v1.7.1 (2024-10-10), against 2026-12 releases of the OTel SDKs `[OB-8]` `[OB-5]` `[OB-6]`. Its docs
present it as cloud-first, with the open-source "Core" described as "not suitable for production" `[OB-7]`. Its
assertion model (selector plus check on span attributes) is what example 5 does in-process `[OB-7]`.

## 4. Tools and current practice

GitHub metadata fetched 2026-12-12.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| opentelemetry-js (`@opentelemetry/api`, `sdk-trace-base`) | TS/JS | Tracing API and SDK; `InMemorySpanExporter` for tests | 3,552★; repo release tag v3.1.2 (2026-12-02) covers the whole monorepo; npm packages used: `@opentelemetry/api` 1.9.1, `@opentelemetry/sdk-trace-base` 2.12.1; OpenTelemetry/CNCF | `[OB-5]` |
| opentelemetry-python | Python | API and SDK; `InMemorySpanExporter` in `sdk.trace.export.in_memory_span_exporter` | 2,742★; v1.46.1 (2026-12-04); OpenTelemetry | `[OB-6]` |
| opentelemetry-go | Go | API and SDK | 6,632★; v1.48.0 (2026-12-03); OpenTelemetry | `[OB-20]` |
| opentelemetry-rust | Rust | API and SDK | 2,788★; opentelemetry-0.33.1 (2026-10-09); OpenTelemetry | `[OB-21]` |
| Node `diagnostics_channel.tracingChannel` | TS/JS (Node) | Built-in start/end/asyncStart/asyncEnd/error events around a traced call | Node core; class "Stable" in v26.15.0 docs | `[OB-17]` |
| everystate `conform` | language-neutral (JSON Lines traces) | Checks a recorded run against a TLA+ spec; `-hidden N` tolerates unlogged steps; exit 12 when the run breaks an invariant | 0.4.6 in arbiter's cache; already used by T-46 | `[OB-16]` |
| Tracetest | any OTel-instrumented service | Trace-based integration/e2e tests (YAML: trigger, selector, assertions) | 1,330★; v1.7.1 (2024-10-10); last push 2025-06-03; Kubeshop | `[OB-7]` `[OB-8]` |
| Argo Rollouts | Kubernetes (any language) | Canary/blue-green with metric-based `AnalysisRun`s | 3,645★; v1.11.0 (2026-12-09); Argo Project | `[OB-18]` |
| Flagger | Kubernetes (any language) | Canary analysis on success rate, duration and custom metrics; automatic rollback | 5,444★; v1.45.0 (2026-09-01); Flux | `[OB-19]` |

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Each requirement names how its failure will be seen: the error signal (span status, `error.type`, a metric) and which SLI a rollout would watch `[OB-11]` `[OB-10]`. | planner, forge spec: one acceptance line "visible when failing via …" (proposed, P6) | none found in `skills/planner` or forge briefs |
| Design review | Ask where traces will differ after the change and which new spans you expect `[OB-12]`. For stateful designs, decide which variables a run must record so conformance is possible. | fresh design review against agreed decisions and checked-in designs (T-49 decisions-aware review, T-50 spec drift check; both borrowed from the EGM review tool) | none |
| Implement | Instrument as you go `[OB-11]`. Follow OTel's error rules: status unset on success, `Error` plus `error.type` on failure, no record for handled errors `[OB-3]`. | rulebook, go/rust engineers | `skills/arbiter-review/references/agents/A2.md` item 6, `A8.md` item 7 (review-time only) |
| Code review | (1) Observability findings get an E4 recipe: an in-memory-exporter test that fails before and passes after (example 5). (2) The state gate checks TS models against recorded test runs (examples 1-4; example 2 runs a-d). (3) Exit 12 becomes evidence (gap 1). (4) Untested guards are reported (gap 2). | A2, A8 proof hints (P4); state gate `statecheck.conform`, `pipeline._conform`, new TS recorder (P1, P2, P3) | `arbiter/statecheck.py` `conform`; `arbiter/covplugin.py` (Python only); `pipeline.state` sets TS to `"not observable"` |
| Test | Trace-based tests assert on spans, events and status, not only outputs `[OB-7]`. e2e reachability may use a span that only the unhappy branch emits. Conformance needs a test that drives each guarded action into its refused state (run a vs b). | e2e-design, e2e-judge, test-engineer | `skills/e2e-design/SKILL.md` step 9 ("a log line, span or metric that only that branch emits") |
| Release | Canary to a small population and compare per-version SLIs with the control, then proceed or roll back `[OB-10]` `[OB-18]` `[OB-19]`. Pre-merge, arbiter only checks readiness: flags wired, failure visible, deploy order. | A8; forge release step; T-63/T-64 | `A8.md` items 2, 4, 7 |
| Operate | Close the loop: watch the new code in production through the instrumentation you added `[OB-11]`. Production conformance is possible in principle: everystate's `-hidden N` tolerates unlogged steps `[OB-16]`, and CCF runs trace validation continuously in CI `[OB-14]`. Sampling means production traces are partial `[OB-4]`. | runtime traces, metrics, alerts; n/a for arbiter (pre-merge reviewer, no production access) | none; out of arbiter's scope |

## 6. Relation to the other booked topics

- **T-56 TLA+:** depends on it. Conformance checks a recorded run against the rendered TLA+ module. Gap 1 changes how
  a TLA+ invariant broken by a real run is reported.
- **T-59 Assertions and invariants in code:** complements it. An invariant asserted in code fails the test directly.
  Conformance finds the same broken state from outside, without editing code (run c).
- **T-54 Contract tests:** overlaps. Trace-based tests over service boundaries (Tracetest) assert on the calls between
  services, close to consumer-driven contracts `[OB-7]`.
- **T-60 Deterministic simulation testing:** complements it. Simulated runs are another trace source, and their order
  of steps is controlled, which helps the async case (§3.2).
- **T-62 Metrics, T-63 Feature flags, T-64 Canary releases:** they own the rollout machinery (§3.4). This file only
  gives them the error-signal rule `[OB-3]` and the canary evaluation basics `[OB-10]`.
- **T-51 Golden tests, T-52 Property-based tests:** a property-based test that drives random call sequences would
  produce many traces for conformance and cover more guard states than hand-written tests [INFERENCE].
- **T-55 Mutation testing:** a mutant that deletes a `span.setStatus` call is the observability analogue of a
  surviving mutant: it measures whether any test checks the error signal [INFERENCE].

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | Conformance exit 12 ("recorded run violates an invariant") becomes evidence: `conform` returns `violated: <inv> by test run N`, and the matching ST candidate cites the run | adopted (T-67) | example 2 run c and example 3 (one class, measured: everystate exit 12, arbiter `error: exit 12`); `[OB-16]` | `statecheck.conform`, `pipeline._conform`, `statecheck.candidates` | Cheapest experiment: a unit test that feeds `es/faithful/trace4.jsonl` to `conform` with the faithful Order machine and expects the new string. Then run seeded Python case 08 plus a lifecycle test through the pipeline and check that the candidate cites the run. |
| P2 | TypeScript runtime recorder for conformance, closing T-48's "not observable": a dependency-free Node preload that wraps the observed class methods with `diagnostics_channel` and writes covplugin's JSON; TS `observe` grammar (`this.` chains, `.length`, `=== null`) evaluated by a small interpreter | proposed | examples 1, 2, 4 (one sync class, node:test only); `[OB-17]` `[OB-13]` | new `arbiter/tsobserve.mjs` (cache, like `tsparse`), `statecheck.observe_spec`, `validate_extraction`, `pipeline._trace_ts` | Cheapest experiment: `node --import ./tsobserve.mjs --test` on `eval/seeded/ts/08-refund-after-ship` with the lifecycle test, then the same under `vitest run` (worker threads) and `jest`. Decide on whether the module hook can wrap an ES class export without editing source. |
| P3 | Do not adopt OpenTelemetry as the conformance transport. Accept OTel spans only as an optional input when the repo already puts model variables in span attributes | proposed | `[OB-2]` (zero-code does not instrument app code); example 4 (same trace, no dependency); size: one example | `docs/decisions.jsonl` note under T-46/T-48; no code | Cheapest experiment: none needed to decide. Revisit if a reviewed repo is found that records state attributes in its own spans. |
| P4 | Observability findings get an E4 recipe: an in-memory-exporter test asserting status `ERROR` and `error.type` on the new failure branch and `UNSET` on success, per OTel's recording-errors rules | proposed | example 5 (Python, measured fail-before/pass-after); `[OB-3]` `[OB-11]` | `A2.md` and `A8.md` "Proof plan hints"; proof agent brief | Cheapest experiment: two seeded cases (Python, TS), each a swallowed error inside an existing span. Measure whether A2/A8 report it and the proof agent produces an E4 with the recipe. |
| P5 | Guard coverage from traces: when traces exist, every action with a non-empty guard must be seen at least once in a state where its guard is false (a refused call); otherwise a `tests` finding names the untested guard | proposed | example 2 run a (one case: coverage satisfied, the wrong model conformed, no trace reached `shipped = true` before `refund`) | `statecheck` (new check over cleaned traces), `pipeline.state` next to the coverage findings | Cheapest experiment: run the check on run a's `traces-seeded.json`. It must name `refund`. On run b's traces it must stay silent. Then measure noise on the Python seeded cases. |
| P6 | Plan/spec asks "how will I know when this isn't working?" for each new failure path: an acceptance line naming the signal | proposed | `[OB-11]` `[OB-12]` (practitioner essays, no measured result) | planner issue template; forge spec | Cheapest experiment: add the line to the next 5 planner issues. Count how many A2/A8 observability findings their PRs get compared with the previous 5. |

## 8. Risks and open questions

- **Recorder intrusion.** Wrapping prototypes changes the code under test. Getters, `#private` fields, `super` calls
  and frozen classes may behave differently under a wrapper. Example 1 covers none of these [INFERENCE].
- **Test runners.** vitest runs tests in worker threads or child processes, and jest in its own module registry. A
  preload must reach each worker and merge their outputs. Untested (P2's experiment).
- **Async interleavings.** A method-level recorder sees one step per settled promise. Check-then-act bugs across
  `await` need steps at the await, which only source-level instrumentation gives [INFERENCE].
- **Untrusted output.** Recorder output is written by code under review. It must go through `clean_traces`, as example
  2 does, and a JS `observe` interpreter must never `eval`.
- **Weak oracle in tests.** The lifecycle test in example 1 asserts what the code does (`shipped` stays true), not the
  contract. Conformance adds value precisely because it judges the run against the model's invariant, not the test's
  assertion. It still needs a test that reaches the state.
- **Convention stability.** OTel's "Recording errors" page is "Development" status `[OB-3]`. A rule built on it should
  cite it as a convention.
- **Production conformance** (Operate) is out of arbiter's pre-merge scope. Sampling `[OB-4]` and abstract specs
  `[OB-15]` make it hard. CCF shows it working in CI on test runs, not on production traffic `[OB-14]`.
- **Open:** do TS repos under review already emit spans around stateful domain methods often enough for P3's input
  path to matter? No data.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| OB-1 | Traces (concepts) | OpenTelemetry | fetched 2026-12-12 | https://opentelemetry.io/docs/concepts/signals/traces/ | docs page, full |
| OB-2 | Instrumentation; Zero-code (concepts) | OpenTelemetry | fetched 2026-12-12 | https://opentelemetry.io/docs/concepts/instrumentation/ and https://opentelemetry.io/docs/concepts/instrumentation/zero-code/ | docs page, full |
| OB-3 | Recording errors (semantic conventions, Status: Development) | OpenTelemetry | fetched 2026-12-12 | https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ | docs page, full |
| OB-4 | Sampling (concepts) | OpenTelemetry | fetched 2026-12-12 | https://opentelemetry.io/docs/concepts/sampling/ | docs page, first ~80 lines |
| OB-5 | opentelemetry-js (InMemorySpanExporter, Tracer, doc/tracing.md) | OpenTelemetry | repo tag v3.1.2, 2026-12-02 (npm api 1.9.1, sdk-trace-base 2.12.1 used) | https://github.com/open-telemetry/opentelemetry-js | source snippets via Context7; metadata |
| OB-6 | opentelemetry-python | OpenTelemetry | v1.46.1, 2026-12-04 | https://github.com/open-telemetry/opentelemetry-python | used in example 5; docs not read; metadata |
| OB-7 | Tracetest docs: Welcome; What is Trace-Based Testing | Kubeshop | © 2025 | https://docs.tracetest.io/ and https://docs.tracetest.io/concepts/what-is-trace-based-testing | docs page, full |
| OB-8 | kubeshop/tracetest repository | Kubeshop | v1.7.1, 2024-10-10; last push 2025-06-03 | https://github.com/kubeshop/tracetest | metadata |
| OB-9 | Monitoring Distributed Systems (SRE book ch. 6) | Rob Ewaschuk, ed. Betsy Beyer / Google | fetched 2026-12-12 | https://sre.google/sre-book/monitoring-distributed-systems/ | full |
| OB-10 | Canarying Releases (SRE workbook ch. 16) | Alec Warner, Štěpán Davidovič et al. / Google | fetched 2026-12-12 | https://sre.google/workbook/canarying-releases/ | full up to "Related Concepts" |
| OB-11 | A Next Step Beyond Test Driven Development | Charity Majors / Honeycomb | 2020-06-23 | https://www.honeycomb.io/blog/a-next-step-beyond-test-driven-development-2 | full |
| OB-12 | What Observability-Driven Development Is Not | Jessica Kerr / Honeycomb | 2023-06-21 | https://www.honeycomb.io/blog/observability-driven-development | full |
| OB-13 | Validating Traces of Distributed Programs Against TLA+ Specifications (arXiv 2404.16075) | Cirstea, Kuppe, Loillier, Merz | 2024-04-24 | https://arxiv.org/abs/2404.16075 | abstract |
| OB-14 | Smart Casual Verification of the Confidential Consortium Framework (arXiv 2406.17455) | Howard, Kuppe, Ashton, Chamayou, Crooks | 2024-06-25 | https://arxiv.org/abs/2406.17455 | abstract |
| OB-15 | eXtreme Modelling in Practice (arXiv 2006.00915) | Davis, Hirschhorn, Schvimer | 2020-05-28 | https://arxiv.org/abs/2006.00915 | abstract |
| OB-16 | `everystate conform -h` | everystate 0.4.6 | local binary, 2026-12-12 | `~/.cache/arbiter/bin/everystate` | full |
| OB-17 | Diagnostics Channel (Node.js v26.15.0 docs) | Node.js | fetched 2026-12-12 | https://nodejs.org/api/diagnostics_channel.html | docs page, TracingChannel sections |
| OB-18 | Analysis & Progressive Delivery | Argo Project | v1.11.0, 2026-12-09 | https://argo-rollouts.readthedocs.io/en/stable/features/analysis/ | docs page, first 300 lines; metadata |
| OB-19 | Metrics Analysis | Flux / Flagger | v1.45.0, 2026-09-01 | https://github.com/fluxcd/flagger/blob/main/docs/gitbook/usage/metrics.md | docs page, first 60 lines; metadata |
| OB-20 | opentelemetry-go | OpenTelemetry | v1.48.0, 2026-12-03 | https://github.com/open-telemetry/opentelemetry-go | metadata |
| OB-21 | opentelemetry-rust | OpenTelemetry | opentelemetry-0.33.1, 2026-10-09 | https://github.com/open-telemetry/opentelemetry-rust | metadata |
