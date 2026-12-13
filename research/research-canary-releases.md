# Canary releases: what staged rollout with automatic rollback catches, and what review must require before merge

Date: 2026-12-12. Keys: `[CN-n]`. Ledger: T-64. Issue: #16.

## 1. Scope and reading depth

This file covers three questions from the topic card:
1. how canary analysis and automatic rollback work (Kayenta/Spinnaker, Argo Rollouts, Flagger);
2. what Google, Netflix, Meta and others report about staged rollout catching defects;
3. what a code review should require before merging a change that will go through a staged rollout.

Reading depth:
- `full`:
  - Google SRE Workbook ch. 16 "Canarying Releases" `[CN-1]` and Appendix C "Results of Postmortem Analysis" `[CN-2]`;
  - the Google Cloud Kayenta launch post `[CN-5]`;
  - Facebook's "Rapid release at massive scale" `[CN-13]`;
  - both AWS Builders' Library articles `[CN-14]` `[CN-15]`;
  - the Google Cloud incident report of 2025-06-13 `[CN-17]`.
- `docs page`:
  - Spinnaker's canary overview `[CN-3]` and "How canary judgment works" `[CN-4]`, both read whole;
  - Argo Rollouts' Analysis page, read from the repository's `docs/features/analysis.md`: the sections on background and inline analysis, failure limits, inconclusive runs and dry-run `[CN-7]`;
  - Flagger's deployment strategies and metrics pages, from the repository's `docs/gitbook/usage/` `[CN-8]`.
- Papers, partly read:
  - Conveyor (OSDI '23) `[CN-9]`: §1, §3.2 and §6.4–6.5 read in the PDF;
  - Gandalf (NSDI '20) `[CN-10]`: abstract, §1 and §3.1–3.2;
  - Holistic Configuration Management (SOSP '15) `[CN-11]`: §3.3 and §6.4;
  - CrowdStrike's Channel File 291 root cause analysis `[CN-16]`: introduction and finding 6.
- `abstract` only: Savor et al. (ICSE '16) `[CN-12]` and Lindon et al. (arXiv 2205.14762) `[CN-18]`.
- Meta's "Making Deployments Safe at Meta" (arXiv 2608.20513) `[CN-19]`: abstract plus a keyword skim of the arXiv HTML. Only the sentences quoted below are used.
- `not read`:
  - Netflix's Kayenta blog post `[CN-6]`: HTTP 403 from netflixtechblog.com, and 403 again from the medium.com mirror;
  - the ACM Queue article "Canary Analysis Service" `[CN-20]`: HTTP 403, Cloudflare bot protection.
  Nothing below rests on either.
- Tool maturity numbers come from the GitHub REST API on 2026-12-12 `[CN-21]`.

The three runnable examples are in `research/examples/canary-releases/` (§2).

## 2. What it is

A **canary** is a small part of production that gets a new release first. The release reaches a few servers, or a small share of the traffic. The rest of production keeps the old release and is called the **control**. Kayenta compares the canary with a **baseline**: a fresh control the same size as the canary, started at the same time with the old release, so the two differ only in the code `[CN-5]`. Google defines canarying as "a partial and time-limited deployment of a change in a service and its evaluation", which decides "whether or not to proceed with the rollout" `[CN-1]`. The name comes from the birds miners carried, because canaries are poisoned by gas sooner than people `[CN-1]`.

A canary process needs three things `[CN-1]`:
1. a way to deploy the change to a subset of the service;
2. an evaluation that decides whether the canary is "good" or "bad";
3. a link from that evaluation into the release process, so a bad result stops or reverts the rollout.

A **staged** (or progressive) rollout repeats this at growing sizes. Facebook pushes to employees, then 2% of production, then 100% `[CN-13]`. AWS goes from one box to one Availability Zone in a low-traffic Region, then to waves of Regions `[CN-14]`. **Automatic rollback** means the deploy system reverts by itself when a metric crosses a limit. Nobody has to be watching `[CN-14]` `[CN-7]`.

**What it checks.** A canary checks how the new code behaves on real production inputs, real dependencies and real load. Tests cannot fully reproduce these, because "your test environments aren't 100% identical to production, and your tests probably don't cover 100% of possible scenarios" `[CN-1]`.

**What it needs.**
- Metrics that can be split by population (canary versus control).
- Enough traffic for a signal.
- A release that can be rolled back safely `[CN-1]` `[CN-15]`.

**What it cannot see.**
- Code that the canary's traffic never runs (example 03, `[CN-17]`).
- Defects that show only at full scale `[CN-11]`.
- Damage a rollback cannot undo, such as data written in a format the old release cannot read `[CN-15]`.
- Harm outside the chosen metrics, for example a data leak `[CN-1]`, footnote 3.

**Example 01** (`research/examples/canary-releases/01-canary-judge/`). Release candidate v2 has two defects:
- it crashes with a `KeyError` when the coupon field is an empty string;
- it makes one DB call per line item instead of one per cart (an "N+1" query: N extra calls for N items).

It runs as a 5% canary beside a 5% baseline of v1. The rest of the fleet runs v1. The output (`v2.out`):

```
  fleet-wide error rate (what a whole-service alert sees): 0.0112
  error_rate             baseline=0.0000 canary=0.2246 ratio=nan -> High (critical)
  db_calls_per_request   baseline=1.0000 canary=2.8589 ratio=2.86 -> High
  score=0 -> FAIL
  action: abort, set canary weight to 0 (rollback)
```

`ratio=nan` is not a bug: the baseline had zero errors, so canary mean / baseline mean divides by zero. The statistical test still finds the canary higher, and because the metric is `critical` that alone fails the canary, as in Spinnaker's "Error spike with NaN baseline" example `[CN-4]`.

A whole-service alert sees about 1% errors. The canary-scoped judge sees 22% and rolls back. The fixed v3 gets score 100 and is promoted (`v3.out`). This matches Google's worked example: "20% errors for 5% of traffic, resulting in a 1% overall error rate" `[CN-1]`.

## 3. Findings

**Changes cause most outages, so the first exposure should be small.** Google's postmortems give the top two outage triggers for 2010–2017 `[CN-2]`. The sample is "thousands of postmortems over the last seven years":

| Trigger | Share of outages |
|---|---|
| binary push | 37% |
| configuration push | 31% |

The SRE book's figure, "roughly 70% of outages are due to changes in a live system", is already in arbiter's A8 brief as S18 (`research/research-axes.md`). A canary limits the cost: the "impact on the budget is directly proportional to the amount of traffic exposed to defects" `[CN-1]`.

**A canary must compare populations, not time windows.** Google calls before/after evaluation risky, because "time is one of the biggest sources of change in observed metrics" `[CN-1]`. Kayenta compares the canary with a freshly deployed baseline, not with the long-running production fleet `[CN-5]`:
- typically three canary instances and three baseline instances;
- traffic share "for example 1%";
- a fresh baseline "minimize[s] startup effects".

Monitoring must break metrics down by population. Example 01 shows why: the fleet-wide rate hides the canary `[CN-1]`. The metric's aggregation window must be "the same as or less than your canary duration" `[CN-1]`.

**Few metrics, chosen for user impact.** Google suggests starting from the service's SLIs (service level indicators: measured numbers users feel, such as the share of successful requests or request latency) and keeping "perhaps no more than a dozen" metrics `[CN-1]`. Noisy metrics such as CPU make the process "flaky or noisy", which leads operators to disable or ignore it `[CN-1]`. Meta reports the same cost at scale: "the dominant operational cost of health checks is not the regressions they catch, but the false positives they raise" `[CN-19]`. Over one year, Meta's quality program cut the fleet-wide false positive rate of deployment health checks from 12.1% to 2.7%. An independent check of 500 random failures by two senior engineers found a 0.5% underreporting bias `[CN-19]`.

**How the judges decide.** The three open-source tools decide in different ways.

*Kayenta (Spinnaker)* `[CN-4]`:
- It runs a Mann-Whitney U test per metric at a fixed 98% confidence. This test asks whether values from one group tend to be larger than values from the other, without assuming a bell curve; in the docs' words, "Are these two sets of numbers meaningfully different?" `[CN-4]`.
- A metric is High or Low only if three conditions hold:
  1. "The 98% confidence interval falls entirely outside a tolerance band", where "The tolerance band is ±(0.25 × |Hodges-Lehmann estimate|)" (the estimated size of the shift between the two groups);
  2. the effect size (how big the change is, by default canary mean / baseline mean) exceeds `allowedIncrease` or `allowedDecrease`;
  3. the metric's `direction` allows that classification.
- A `critical` metric that fails sets the score to 0.
- The canary also fails automatically under the "50% NODATA rule: If 50% or more of all metrics are classified as `Nodata`".
- The final score is classified Pass, Marginal or Fail against thresholds. Marginal can start a human approval path `[CN-5]`.

*Argo Rollouts* `[CN-7]`:
- It runs an `AnalysisTemplate` query (for example Prometheus) at an interval, with a `successCondition` or `failureCondition`.
- The `failureLimit` default of 0 tolerates no failed measurement.
- A failed run aborts the rollout and sets the canary weight back to zero.
- An Inconclusive run pauses for a human.
- `dryRun` lets a new metric be observed without blocking.

*Flagger* `[CN-8]`:
- It checks a `thresholdRange` per metric, for example request success rate of at least 99% and P99 latency of at most 500 ms.
- It rolls back after `threshold` failed checks.
- Time to promote is `interval * (maxWeight / stepWeight)`. Time to roll back is `interval * threshold`.

**Sequential tests detect sooner.** Netflix describes sequential tests that let "canary tests ... be continuously monitored, permitting regressions to be rapidly detected while strictly controlling the false detection probability throughout", with two Netflix case studies `[CN-18]`. Only the abstract was read, so no numbers are quoted here.

**Industrial evidence that staged rollout catches defects.** All of it is self-reported by the operators.

*Microsoft Azure, Gandalf* `[CN-10]`. Azure's safe deployment order is "stage, canary, pilot, light region, heavier region, half region pairs, other half of region pairs". Gandalf watches rollouts and stops bad ones. Results:
- data-plane rollouts: 92.4% precision and 100% recall over 8 months, with "155 critical failures" caught "at the early stage";
- control-plane rollouts: 94.9% precision and 99.8% recall over "1200+ region-level deployments", with two missed issues and two false alarms.

*Meta, Conveyor* `[CN-9]`. The data covers more than 30,000 deployment pipelines:
- 5.4% of deployments fail, but "the majority of those failed deployments are caught during early deployment phases with little to no production impact";
- only 0.92% of finished deployments are "manually reverted or patched by developers";
- health-check failure is "the top reason for deploy failures";
- a health check compares error rate, latency and engagement of the updated tasks before and after the update, and "by default, a failed health check triggers Conveyor to revert the release";
- for services other than ML models, "the majority of release failures are detected by standard builds and tests (canary, IntegrTest, and PerfTest)".

*Facebook configuration changes* `[CN-11]`. The canary service first tests a configuration change on 20 servers, then on a full cluster. Three incidents:
1. A new config used a schema the deployed code could not read, because the code change had missed its release branch. The canary caught "a log spew" on 20 servers and "prevented an outage".
2. An engineer overrode a canary rejection as "a false positive". It was not: the config triggered a latent race condition.
3. A load problem passed the 20-server canary and appeared only site-wide. Facebook then added a cluster-sized phase.

In a three-month analysis of high-impact incidents, 16% were configuration-related. Of these, 22% were "valid config changes exposing code bugs".

*Facebook web pushes* `[CN-13]`. Facebook moved facebook.com to quasi-continuous "push from master" in 2016–2017. It rolled the new system out to 50% of employees, then to 0.1%, 1% and 10% of production traffic. Each release now goes to employees, then 2%, then 100% "over a few hours, so we can stop the push if we find any problems".

*Facebook and OANDA, Savor et al.* `[CN-12]`. The study claims continuous deployment scaled the team 20x and the code base 50x "without negatively impacting developer productivity or software quality". Only the abstract was read.

*Netflix and Waze* `[CN-5]`. Netflix expected Kayenta "to be making thousands of canary judgments per day" by the end of 2018. Waze cites "1000+ pipelines running in production". These are launch-post quotes, not measurements.

**Failures when staging was missing or bypassed.**

*CrowdStrike Channel File 291 (2024).* CrowdStrike's root cause analysis lists as finding 6: "Each Template Instance should be deployed in a staged rollout". Its mitigation adds "canary testing" and "successively ... wider deployment rings", with "bake-in time" between rings `[CN-16]`.

*Google Cloud, 2025-06-12* `[CN-17]`. The new quota-check code went "through our region by region rollout, but the code path that failed was never exercised during this rollout due to needing a policy change that would trigger the code". The code "did not have appropriate error handling nor was it feature flag protected". A policy with blank fields then "replicated globally within seconds" and crashed the binaries everywhere. Google committed to two fixes:
- feature-flag protect every change to critical binaries, "disabled by default";
- propagate replicated data "incrementally with sufficient time to validate and detect issues".

Example 03 shows the same shape (`unsafe.out`):

```
[unsafe] canary: 0/1000 errors -> PASS (promote to 100%)
[unsafe] new function limits_check: 0/1 body lines executed during canary
[unsafe] after 100%: policy push with blank `limits` -> crash on every server: 'NoneType' object is not subscriptable
```

A canary verdict covers only the code paths the canary's traffic ran. This is the main limit that review can address.

**Rollback must be safe before the rollout starts.** AWS states this most directly `[CN-15]`. "The most common reason for not being able to roll back is a change of protocol", for example a new on-disk compression or a changed heartbeat period. "Such subtle changes are hard to analyze by reading code or design documents", so AWS verifies each change with **upgrade-downgrade testing** in three stages:
1. deploy to about half the fleet, so old and new versions coexist;
2. complete the deployment;
3. roll back.

The test environment needs more than one server per service, and the deploy configuration must match production. Two past escapes came from a single-server test environment and from an all-at-once test deploy `[CN-15]`.

The fix is a **two-phase deployment**:
1. *Prepare*: every server learns to read the new format.
2. *Activate*: servers start writing it.

Both phases cannot be rolled back together. Readers go before writers when rolling forward, and writers go before readers when rolling back `[CN-15]`. Example 02 (`one-step.out`, `two-phase.out`) runs this test in TypeScript:
- the one-step format change fails with old and new servers coexisting: `cannot parse {"total":1.25}`;
- the two-phase split passes;
- a third test confirms that activate cannot roll back straight to v1.

AWS's pipeline adds a one-box stage: the new code goes to a single virtual machine, container or small share of Lambda invocations first. **Bake time** is the wait after a stage finishes, while alarms keep watching, before the change is promoted to the next stage. The one box serves "at most ten percent" of a Region's or Availability Zone's requests and rolls back on metrics scoped to that box `[CN-14]`. Bake times `[CN-14]`:

| Stage | Minimum bake time |
|---|---|
| after each one-box stage | 1 hour |
| after the first regional wave | 12 hours |
| after each later wave | 2–4 hours |

Bake time also requires a minimum count of data points, for example "wait for at least 100 requests to the Create API".

**Config and data need the same staging as code.** AWS deploys runtime config and feature flags "in a dedicated configuration pipeline" with the same automatic rollback `[CN-14]`. Flagger starts a canary on changes to ConfigMaps and Secrets as well as the pod spec `[CN-8]`. The CrowdStrike and Google Cloud incidents both came through a content or data channel that the code's staged rollout did not cover `[CN-16]` `[CN-17]`. Feature flags separate a feature's launch from the binary's release, so a bad feature can be switched off without a new build `[CN-1]` `[CN-13]`.

**What this means for review** `[INFERENCE]`. A reviewer cannot run a canary, but can check three things that decide whether the canary will protect anything:
1. the change can roll back (mixed-version safety);
2. the canary will exercise the new code, or the new code sits behind a default-off flag;
3. the new failure mode emits a signal that can be split by version.

Arbiter already asks for part of this: A8 items 4 and 7, A5 items 3 and 4. §5 and §7 turn the rest into checks.

## 4. Tools and current practice

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Argo Rollouts | any (Kubernetes controller, Go) | `Rollout` CRD with canary/blue-green steps; `AnalysisTemplate` queries (Prometheus, Datadog, ...); abort sets canary weight to 0; Inconclusive pauses | 3,645 stars; v1.11.0, 2026-12-09; argoproj (CNCF) | `[CN-7]` `[CN-21]` |
| Flagger | any (Kubernetes operator, Go) | Canary, A/B, blue/green and mirroring over service meshes and ingresses; built-in success-rate and P99 checks; `MetricTemplate` for custom queries; rollback after `threshold` failures | 5,444 stars; v1.45.0, 2026-09-01; fluxcd (CNCF) | `[CN-8]` `[CN-21]` |
| Kayenta (in Spinnaker) | any (service, Java/Kotlin) | Automated canary analysis: fetches canary and baseline series, Mann-Whitney judge, weighted score, Pass/Marginal/Fail | `spinnaker/kayenta` archived (1,302 stars, last tag v2.42.2, 2025-05-21); now in the `spinnaker/spinnaker` monorepo (9,823 stars, release 2026.2.7, 2026-12-01) | `[CN-3]` `[CN-4]` `[CN-21]` |
| AWS internal pipelines | n/a (internal) | One-box, waves, bake time, aggregate rollback alarms, upgrade-downgrade testing | internal; described in the Builders' Library | `[CN-14]` `[CN-15]` |
| Meta Conveyor and Service Health Checker | n/a (internal) | Phased in-place updates; moving-target health checks with absolute, A/B or time-based thresholds; revert on failure | internal; OSDI '23, arXiv 2026 | `[CN-9]` `[CN-19]` |
| Azure Gandalf | n/a (internal) | Correlates fault signals with ongoing rollouts and stops bad ones | internal; NSDI '20 | `[CN-10]` |

None of these tools works on source code. They act on the running service. For arbiter's four languages, the review-time parts are ordinary tests: an upgrade-downgrade test in the project's own runner (example 02 uses `node:test`), and a flag guard checked in the diff `[INFERENCE]`.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Decide whether the change needs a staged rollout. If it does, choose the canary metric and rollback signal, and whether to split it into prepare/activate `[CN-15]` `[CN-1]`. | devrem planner and forge spec. Proposed: a "Rollout" section in the issue template, filled only when the change touches a persisted or wire format, config, or a cross-service call (proposal P4). | none. `planner/references/issue-template.md` (devrem 1.11.0) has no rollout or rollback section. |
| Design review | Check that each phase is rollback-safe on its own, and that readers deploy before writers `[CN-15]`. Check that the new path can be switched off without a build `[CN-17]` `[CN-13]`. | EGM-style fresh review (T-49 decisions check, T-50 spec drift) reading the Rollout section. | none |
| Implement | Write code that a canary can protect. Serializers tolerate unknown fields `[CN-15]`. New risky paths go behind default-off flags `[CN-17]`. Metrics carry a version or population label `[CN-1]`. | rulebook entries for the go/rust engineers (proposed under P1 and P3: the same checks phrased as rules for the implementer). | none specific. `skills/arbiter-review/references/agents/A8.md` item 2 checks that flags are wired, not that they default off. |
| Code review | **Rollback safety**: a format or protocol change readable only by the new release. **Dormant path**: new code reachable only through data or config that the canary will not carry, with no flag guard. **Canary-blind failure**: a new failure mode with no signal split by version. **Unstaged channel**: config or data published globally outside the staged pipeline `[CN-15]` `[CN-17]` `[CN-1]` `[CN-16]`. | A5 (wire, storage and migration format), A8 (deploy order, flags, observability), A2 (missing rollback). Verifier V and proof agent P replay the finding as a mixed-version test (example 02 is the shape). Proposals P1–P3. | `skills/arbiter-review/references/agents/A5.md` items 3–4 (wire/schema rename, migration order); `A8.md` item 4 (deploy order) and item 7 (failure mode with no log, metric or alert); `A2.md` (missing rollback). None names mixed-version coexistence or rollback of written data. |
| Test | Write an upgrade-downgrade test: half fleet, full fleet, rollback, with traffic in every stage `[CN-15]`. Write a test with the input that triggers the new path, for example blank or null config fields `[CN-17]`. | e2e-design obligations; test-engineer. Proposed: a "mixed-version" obligation class in e2e-design (P1). | `skills/e2e-design/references/unhappy.md` §8 (partial failure, rollback, idempotency, concurrency) covers transaction rollback, not deploy rollback. |
| Release | The canary runs: staged weights, a canary-scoped judge, bake time, automatic rollback `[CN-7]` `[CN-8]` `[CN-4]` `[CN-14]`. | Outside arbiter; the project's deploy system runs it. forge's releaser (`evidence.json`, PR `## Evidence` table) could carry the rollout plan into the PR body (P4). | forge `SKILL.md` "Ship it as stacked PRs" (release-engineer evidence) has no rollout field. |
| Operate | Health checks and auto-rollback alarms; tuning false positives `[CN-19]`; correlating faults with rollouts `[CN-10]`. | runtime metrics and traces (T-61, T-62). arbiter: n/a, because it never sees production. Feeding rollback outcomes back into review rules is possible but unproven `[INFERENCE]`. | none |

## 6. Relation to the other booked topics

- **T-63 Feature flags**: the closest partner. Flags separate launch from release, and they protect a dormant path that the canary cannot exercise `[CN-17]` `[CN-1]`. The dormant-path check (P2) is best shared with T-63's proposals rather than duplicated.
- **T-62 Metrics (SLOs, golden signals)**: canary metrics should be SLIs `[CN-1]`. Both topics need "a new failure mode emits a signal". P3 depends on T-62's naming of required signals.
- **T-61 Observability and rollout with traces**: a canary needs per-population attribution `[CN-1]` `[CN-9]`. Trace or metric labels carrying the release version are the shared mechanism.
- **T-54 Contract tests**: mixed-version safety is a contract between release N and release N+1 of the same service. A consumer-driven contract test against the previous release is one way to run P1 `[INFERENCE]`.
- **T-52 Property tests**: "every read returns what was written, under any interleaving of old and new servers" is a property. Example 02 runs a fixed interleaving; a property test would generate many `[INFERENCE]`.
- **T-60 Deterministic simulation testing**: it can simulate a mixed-version fleet with rollback, as a seeded and replayable form of the upgrade-downgrade test `[INFERENCE]`.
- **T-56 TLA+**: a two-phase deployment is a small state machine over (server versions, data formats). Arbiter's state gate could in principle model "activate then roll back to v1" as a violating trace `[INFERENCE]`.
- **T-59 Assertions and invariants**: assertions that fail fast make a bad canary visible as errors instead of silent corruption `[INFERENCE]`.
- **T-53 Fuzzing**: complements P2 by finding the blank or null config input before release.
- **T-51, T-55, T-57, T-58**: no direct overlap.

## 7. Proposals

| id (TBD) | title | status proposed | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| P1 | Review flags format and protocol changes that are not rollback-safe (mixed-version coexistence and rollback of written data) | proposed | `[CN-15]` (AWS: protocol change is "the most common reason for not being able to roll back"); `[CN-11]` (schema/code skew incident); example 02 (one toy case each in TS, failing and passing). Size: industry practice reports plus one runnable demo; no measured review recall. | `A5.md` checklist (new item: a changed persisted, wire or cache format, or a changed shared constant such as a heartbeat or timeout, that the previous release cannot read or that cannot be read after rollback); proof hint: extend A5's existing E4 ("compile or run an old caller fixture against the new code") so the old caller can be the previous release run against data the new release wrote, i.e. an upgrade-downgrade test in the repo's runner; rulebook rule for implementers: readers deploy before writers; e2e-design "mixed-version" obligation | Cheapest experiment: add 2 seeded cases (Python, TS) with a one-step format change and 1 clean two-phase case. Measure A5 recall and false positives before and after the checklist item (about 1 hour plus one seeded eval run). |
| P2 | Review flags a dormant path: changed code reachable only through config or data the canary will not carry, with no default-off flag and no test of the triggering input | proposed | `[CN-17]` (Google Cloud 2025-06-12: path "never exercised during this rollout"); `[CN-11]` (22% of config incidents are "valid config changes exposing code bugs"); example 03. Size: two incident reports and one demo; no measured recall. | `A8.md` item 2 extended (a flag must exist and default off for a new path keyed on runtime config or data); A1b for the null/blank field; shared with T-63 | Seeded case reproducing the shape of example 03 in Python and Go; check whether A1b or A8 flags it today. If both already do, close as covered. |
| P3 | A new failure mode must emit a signal that can be split by release version or population | proposed | `[CN-1]` (breakdown by canary versus control; fleet-wide monitoring "isn't sufficient"); `[CN-9]` (health checks on "moving targets"); example 01 (fleet 0.0112 versus canary 0.2246). Size: practice guidance plus one demo. | `A8.md` item 7: add "and the metric or log carries the version or deployment label the repo already uses"; rulebook rule for implementers: label new metrics with the release version; depends on T-62's signal naming | Grep 5 Go and TS services in the eval corpus for an existing version label on metrics. If none has one, the check has no precedent to cite and should be dropped. |
| P4 | Plans and PRs for rollout-risky changes carry a short Rollout section: blast radius, stages, rollback signal and threshold, rollback safety, and the flag that guards the new path | proposed | `[CN-14]` (waves, one-box, bake time, aggregate alarms); `[CN-1]` (metrics, duration); `[CN-16]` (missing staged rollout listed as a root-cause finding); `[CN-9]`. Size: industry practice; no measurement of effect on defect escape. | devrem planner `issue-template.md` (optional section); forge releaser PR body; arbiter SPEC/DECIDE may check that it exists when A5 or A8 tagged the diff | Retro over the last 20 closed remembrance issues: count how many touched a format, config or cross-service call. Under 2 → drop P4 as overhead. |

Not proposed: arbiter running or judging canaries. Canary analysis needs production traffic and metrics that a pre-merge reviewer does not have `[CN-1]` `[CN-4]`.

## 8. Risks and open questions

- **Evidence quality.** Every effectiveness number here is self-reported by its operator, in its own setting:
  - Gandalf's precision and recall `[CN-10]`;
  - Conveyor's 5.4% and 0.92% `[CN-9]`;
  - Meta's 12.1% to 2.7% false positive rate `[CN-19]`.

  No controlled study comparing staged and unstaged rollout of the same changes was found. "Canary catches X% of defects" has no source.
- **Arbiter's users may not run canaries.** remembrance and remedy are the owner's projects. Whether they have a staged deploy at all was not checked. P1 and P2 still help without a canary, because rollback safety and flag guards matter for any deploy. P3 and P4 matter less `[INFERENCE]`.
- **False positives.** Every format change is not a rollback risk:
  - serializers that keep unknown fields make most additions safe `[CN-15]`;
  - a single-process tool with no persisted state has no mixed-version window `[CN-15]`.

  P1's item must name these exclusions.
- **Canary blind spots review cannot fix:**
  - load-only defects `[CN-11]`;
  - shared failure domains, where a bad canary also hurts the control `[CN-1]`;
  - low traffic, where the signal is too weak `[CN-19]`.
- **Unread sources.** `[CN-6]` (Netflix Kayenta post) and `[CN-20]` (ACM Queue "Canary Analysis Service") are primary sources on canary statistics, and both returned 403. If a later reader fetches them, they may change the description of Kayenta's history, not the proposals.
- **Argo `failureLimit` wording.** The background-analysis example calls the run Failed "if ... there are three such measurements", with `failureLimit: 3`. The field definition says "the maximum number of failed run an analysis is allowed" `[CN-7]`. Whether failure starts at the third or the fourth failed measurement was not tested.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| CN-1 | The Site Reliability Workbook, ch. 16 "Canarying Releases" | Alec Warner, Štěpán Davidovič et al., Google | 2018 | https://sre.google/workbook/canarying-releases/ | full |
| CN-2 | The Site Reliability Workbook, Appendix C "Results of Postmortem Analysis" | Google | 2018 | https://sre.google/workbook/postmortem-analysis/ | full |
| CN-3 | Canary Overview | Spinnaker project | modified 2026-02-14 | https://spinnaker.io/docs/guides/user/canary/canary-overview/ | docs page |
| CN-4 | How canary judgment works | Spinnaker project | modified 2026-02-14 | https://spinnaker.io/docs/guides/user/canary/judge/ | docs page (whole) |
| CN-5 | Introducing Kayenta: an open automated canary analysis tool from Google and Netflix | Nikhil Kaul, Andrew Phillips, Google Cloud | 2018-04-10 | https://cloud.google.com/blog/products/gcp/introducing-kayenta-an-open-automated-canary-analysis-tool-from-google-and-netflix | full |
| CN-6 | Automated Canary Analysis at Netflix with Kayenta | Netflix Technology Blog | 2018 | https://netflixtechblog.com/automated-canary-analysis-at-netflix-with-kayenta-3260bc7acc69 | not read: HTTP 403 (also from the medium.com mirror) |
| CN-7 | Analysis & Progressive Delivery | Argo project | master, fetched 2026-12-12 | https://github.com/argoproj/argo-rollouts/blob/master/docs/features/analysis.md | docs page (sections listed in §1) |
| CN-8 | Deployment Strategies; Metrics Analysis | Flux project (Flagger) | main, fetched 2026-12-12 | https://github.com/fluxcd/flagger/blob/main/docs/gitbook/usage/deployment-strategies.md ; https://github.com/fluxcd/flagger/blob/main/docs/gitbook/usage/metrics.md | docs page |
| CN-9 | Conveyor: One-Tool-Fits-All Continuous Software Deployment at Meta | Boris Grubic et al., Meta (OSDI '23) | 2023-07 | https://www.usenix.org/conference/osdi23/presentation/grubic | §1, §3.2, §6.4–6.5 |
| CN-10 | Gandalf: An Intelligent, End-To-End Analytics Service for Safe Deployment in Large-Scale Cloud Infrastructure | Ze Li et al., Microsoft Azure (NSDI '20) | 2020-02 | https://www.usenix.org/conference/nsdi20/presentation/li | abstract, §1, §3.1–3.2 |
| CN-11 | Holistic Configuration Management at Facebook | Chunqiang Tang et al., Facebook (SOSP '15) | 2015-10 | https://research.facebook.com/publications/holistic-configuration-management-at-facebook/ | §3.3, §6.4 |
| CN-12 | Continuous Deployment at Facebook and OANDA | Tony Savor, Mitchell Douglas, Michael Gentili, Laurie Williams, Kent Beck, Michael Stumm (ICSE '16) | 2016-05 | https://research.facebook.com/publications/continuous-deployment-at-facebook-and-oanda/ | abstract |
| CN-13 | Rapid release at massive scale | Chuck Rossi, Facebook | 2017-08-31 | https://engineering.fb.com/2017/08/31/web/rapid-release-at-massive-scale/ | full |
| CN-14 | Automating safe, hands-off deployments | Clare Liguori, Amazon Builders' Library | 2020-06-18 | https://aws.amazon.com/builders-library/automating-safe-hands-off-deployments/ | full |
| CN-15 | Ensuring rollback safety during deployments | Sandeep Pokkunuri, Amazon Builders' Library | n.d. | https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/ | full |
| CN-16 | External Technical Root Cause Analysis — Channel File 291 | CrowdStrike | 2024-08-06 | https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf | introduction, finding 6 |
| CN-17 | Google Cloud incident report, 12 June 2025 (Service Control) | Google Cloud | 2025-06-13 | https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW | full |
| CN-18 | Rapid Regression Detection in Software Deployments through Sequential Testing | Michael Lindon, Chris Sanden, Vaché Shirikian, Netflix | 2022-05-29 | https://arxiv.org/abs/2205.14762 | abstract |
| CN-19 | Making Deployments Safe at Meta: Health Checks for Continuous Change-Safety | Prakash KL, Anton Korenkov, Uttam Thakore, Christopher Hegre, Meta | 2026-08-20 | https://arxiv.org/abs/2608.20513 | abstract; HTML keyword skim |
| CN-20 | Canary Analysis Service | Štěpán Davidovič, Betsy Beyer, ACM Queue | 2018 | https://queue.acm.org/detail.cfm?id=3194655 | not read: HTTP 403 (Cloudflare bot protection) |
| CN-21 | GitHub repository metadata (stars, latest release) for argoproj/argo-rollouts, fluxcd/flagger, spinnaker/kayenta, spinnaker/spinnaker | GitHub REST API | 2026-12-12 | https://api.github.com/repos/argoproj/argo-rollouts (and the others) | API response |
