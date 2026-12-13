# Feature flags: how should arbiter review a change that adds, uses or removes a flag, and where do flags belong in the SDLC?

Date: 2026-12-12. Keys: `[FF-n]`. Ledger: T-63. Issue: #16.

## 1. Scope and reading depth

| Key | What was read | Depth |
|---|---|---|
| `[FF-1]` | Hodgson, "Feature Toggles (aka Feature Flags)", martinfowler.com | full |
| `[FF-2]` | OpenFeature specification: §1 flag evaluation (1.3–1.4), §4 hooks overview, `types.md` error codes, Appendix A in-memory provider | docs page (those sections) |
| `[FF-3]` | Ramanathan, Clapp, Barik, Sridharan, "Piranha: Reducing Feature Flag Debt at Uber", ICSE-SEIP 2020 (author PDF) | full |
| `[FF-4]` | uber/piranha `README.md` and `POLYGLOT_README.md` | README |
| `[FF-5]` | Unleash docs, "Feature flags" concept page | docs page |
| `[FF-6]` | LaunchDarkly docs, "Guarded rollouts" | docs page |
| `[FF-7]` | LaunchDarkly docs, "Code references" | docs page |
| `[FF-8]` | SEC order In the Matter of Knight Capital Americas LLC, Release 34-70694 (2013) | full text; ¶1 and ¶¶12–17 used |
| `[FF-9]` | Mahdavi-Hezaveh, Dremann, Williams, "Software Development with Feature Toggles: Practices used by Practitioners", arXiv 1907.06157 | abstract |
| `[FF-10]` | Rahman, Querel, Rigby, Adams, "Feature Toggles: Practitioner Practices and a Case Study", MSR 2016 (author PDF) | abstract, §4.2 and Table 1 |
| `[FF-11]` | Tërnava, "Feature Toggle Dynamics in Large-Scale Systems", arXiv 2604.15872 | abstract |
| `[FF-12]` | Chandratre, Datar, "Automating Feature Flag Cleanup at Scale with Multi-Agent LLM Systems: An Industrial Experience at DoorDash", arXiv 2610.31351 | abstract |
| `[FF-13]` | Rahman, Fei, Sharma, Roy, "TS-Detector: Detecting Feature Toggle Usage Patterns", arXiv 2505.05326 | abstract |
| `[FF-14]` | Prutchi, Campos Junior, Murta, "How the adoption of feature toggles correlates with branch merges and defects in open-source projects?", arXiv 2007.05760 | abstract |
| `[FF-15]` | Google SRE Workbook, "Canarying Releases" | docs page (section "Separating Components That Change at Different Rates") |
| `[FF-16]` | OpenFeature Python SDK docs and JS SDK README / `flag-configuration.ts`, via Context7 (`/websites/openfeature_dev`, `/open-feature/js-sdk`) | docs page |
| `[FF-17]` | GitHub API repository and release metadata, fetched 2026-12-12 | metadata |
| `[FF-18]` | Polyglot Piranha paper, PLDI 2024 (linked from `[FF-4]`), `https://dl.acm.org/doi/10.1145/3656429` | not read: HTTP 403 (Cloudflare challenge) |

arXiv abstracts came from the arXiv API on 2026-12-12. Behaviour of the OpenFeature SDKs, Polyglot Piranha and arbiter's
own trigger and state-gate code was observed by running them (§2 and `research/examples/feature-flags/`).

## 2. What it is

A **feature flag** (also called a feature toggle) is a named switch read at run time. It picks one of two or more code
paths inside the same deployed program: "ship alternative codepaths within one deployable unit and choose between them
at runtime" `[FF-1]`. Hodgson names the parts:

- the **toggle point** is the `if` in the code;
- the **toggle router** decides the value;
- the **toggle configuration** is what the router reads;
- the **toggle context** is the request or user the decision is about `[FF-1]`;
- a **decision object** collects every flag decision behind named methods, so the toggle point asks a question instead
  of naming a flag: `if (featureDecisions.includeOrderCancellationInEmail()) ...` `[FF-1]`.

```python
if client.get_boolean_value("new-coupon-rules", False):   # toggle point; False is the default value
    ...new rules...
else:
    ...legacy rules...
```

**Four kinds of flag** `[FF-1]`:

| Kind | Purpose | Lifetime | How dynamic |
|---|---|---|---|
| Release | Hides unfinished code on trunk | Days to weeks | Static |
| Experiment | Sends user cohorts down different paths for A/B tests | Hours to weeks | Per request |
| Ops | Lets operators turn a feature off quickly | Usually short; a few kill switches live for years | Changed at run time, without a deploy |
| Permission | Gives premium or beta users a feature | Can live for years | Per request |

Unleash uses the same kinds and gives each type a default expected lifetime: release 40 days, experiment 40 days,
operational 7 days, kill switch permanent, permission permanent, sunset 90 days `[FF-5]`.

**What flags make a reviewer check.**
- **Both sides of the switch are live code.** "We must perform test our artifact in **both** states" `[FF-1]`.
- **The default is behaviour too.** In OpenFeature, every evaluation call takes a required default value. On any
  "abnormal execution" the call must return that default and must not throw `[FF-2]`, Requirement 1.4.10. A missing
  flag, a provider that is not ready and a type mismatch all count as abnormal: they are the error codes
  `FLAG_NOT_FOUND`, `PROVIDER_NOT_READY` and `TYPE_MISMATCH` `[FF-2]`.
- **A flag has a carrying cost until it is deleted.** "Savvy teams view their Feature Toggles as inventory which comes
  with a carrying cost" `[FF-1]`.

**What review cannot see.** Which value the flag service will serve in production, and who will flip it. Those live
outside the repo (toggle configuration in a database or a vendor service) `[FF-1]` `[FF-5]`. A reviewer sees only the
code, the default value and any registry file that is checked in.

**Small example.** `research/examples/feature-flags/py-both-states/`:
- A suite that runs only the default (off) state passes (`off_only.out`: 3 passed).
- Running every test in both states with OpenFeature's `InMemoryProvider` fails on the flag-on path, with totals of
  −300 and −270 cents (`both_states.out`). The bug: the new rules subtract the coupon without clamping at 0, which
  breaks the module's contract "a total is never negative" (`pricing.py` lines 1 and 12).
- The fix passes 6 of 6 (`fixed.out`).

## 3. Findings

**The cost of a forgotten or reused flag is real and documented.**
- On 1 August 2012, Knight Capital's router SMARS processed 212 small retail orders. It sent millions of orders over
  about 45 minutes, got more than 4 million executions in 154 stocks, and Knight "lost over $460 million" `[FF-8]` ¶1.
- The SEC order gives the mechanism:
  - The new RLP code "repurposed a flag that was formerly used to activate the Power Peg code". Power Peg had been unused
    since 2003 but "remained present and callable" `[FF-8]` ¶13.
  - A technician did not copy the new code to one of the eight servers `[FF-8]` ¶15.
  - On that server, orders carrying the repurposed flag "triggered the defective Power Peg code" `[FF-8]` ¶16.
- Three flag hazards meet in this one incident: dead code behind a flag, a reused flag name, and a deploy that left
  servers disagreeing on what the flag meant. The Piranha paper cites it as its motivating outage `[FF-3]` §2.
- Unleash's guidance targets the reuse hazard directly. It offers naming patterns "preventing the reuse of old names,
  which could accidentally re-enable outdated features". It also warns against deleting an archived flag while code
  still references it, because a new flag with the same name "might unintentionally reactivate old code" `[FF-5]`.

**Flags pile up; removal lags addition.**
- **Chrome** (39 releases over five years `[FF-10]` §4.2):
  - 263 toggles at release 5 grew to 1,040 at release 42;
  - 2,409 distinct toggles were used, 70% of them removed at some point;
  - the median release added 73 toggles and removed 43;
  - a clean-up campaign at release 35 "lost its momentum at release 39".
- **Kubernetes and GitLab** (over 4,000 toggle events `[FF-11]`):
  - removals lag additions by about 35% (Kubernetes) and 13% (GitLab);
  - median toggle lifespan is 734 and 185 days;
  - 1.33% and 0.73% of toggles become "de facto permanent".
- **DoorDash:** more than 56,000 flags across 623 repositories, 1,659 of them stale in May 2026, with an internal
  estimate of one to two hours per manual clean-up `[FF-12]`.

**Automated removal works when the code follows a pattern.**
- Uber's Piranha takes three inputs: a flag name, the behaviour to keep ("treated" or "control"), and the flag's owner.
  It rewrites the code and sends the diff to that owner for review `[FF-3]` §4.1.
- Results from December 2017 to May 2019 (Objective-C, Java, Swift) `[FF-3]` abstract:
  - diffs for 1,381 flags, 17% of all flags;
  - 65% landed without changes;
  - over 85% compiled and passed tests;
  - developers acted on more than 88%.
- A flag counted as stale once it was unmodified in the flag system for a team-set period, "e.g., 8 weeks" `[FF-3]` §4.
- **Why removal is hard** `[FF-3]` §3:
  - Staleness is ambiguous, because kill switches stay at 100% on purpose.
  - Owners leave.
  - Building new features is rewarded more than reducing technical debt.
  - Tests that flip flag state by hand are hard to clean up automatically.
- **Piranha's recommendations** `[FF-3]` §6:
  - set an owner and an expiry date when the flag is created;
  - use flag APIs that return booleans;
  - call them inside the conditional instead of storing and reusing the value across classes;
  - put flag-specific code directly in the conditional's branch;
  - name tests after functionality, not after the flag state, and annotate them with the flag and treatment.
- **LLM clean-up at DoorDash:** a multi-agent system produced engineer-approved removal PRs for 45 of 50 stale flags
  (90%), at an average of $4.79 and 13.8 minutes per clean-up `[FF-12]`.

**Practitioners converge on a few practices.**
- A review of 99 grey-literature artefacts and 10 papers, plus a survey of practitioners from 38 companies, found 17
  practices in four groups: management, initialization, implementation and clean-up. Every survey respondent used a
  dedicated flag tool. Frequent practices were documenting flag metadata, "setting up the default value", and logging
  flag changes `[FF-9]`.
- Hodgson's practices `[FF-1]`:
  - keep legacy behaviour on "off" and new behaviour on "on";
  - test the production configuration plus the flags about to be turned on, and test the fall-back with them off;
  - add a removal task to the backlog when a release toggle is created;
  - use expiry dates or "time bombs" that fail a test after the date;
  - cap the number of live flags.

**Toggle code smells can be detected, with modest precision.** TS-Detector looks for five toggle usage patterns
across ten projects in six languages. It reports true-positive rates of 80% (Spread), 86.4% (Nested) and 66.6% (Dead),
and a 100% true-negative rate for Mixed and Enum usages; the abstract gives no true-positive rate for those two
`[FF-13]`.

**Evidence that flags reduce defects is weak.** Across 949 open-source projects, adopting a toggle framework went
with lower merge effort and longer average defect-fix time. The authors "could not confirm" that toggles caused the
increase `[FF-14]`. [INFERENCE] Flags are a risk-control tool with their own risks, not a proven quality lever. Review
should treat them that way.

**OpenFeature makes the default value a contract.**
- OpenFeature is a vendor-neutral API standard and a CNCF incubating project `[FF-16]` `[FF-17]`.
- Every typed evaluation has a required `default value` `[FF-2]` 1.3.1.1.
- The client "MUST NOT throw" and "must always return the `default value` in the event of abnormal execution" `[FF-2]`
  1.4.10.
- Evaluation methods "SHOULD NOT write log messages". The spec's own example is a deploy that lands before its flag
  exists, which would flood the logs with `FLAG_NOT_FOUND` `[FF-2]` 1.4.11. So a missing flag is silent by design.
- The two SDK behaviours this research used were checked by running them:
  - **Missing flag** (`flag-registry/typo_demo.out`): the Python SDK returned `value=False reason=ERROR
    error_code=FLAG_NOT_FOUND` for a misspelt key, and code reading the misspelt key stayed on `legacy` while the real
    flag was on.
  - **Default `true`** (`ts-safe-default/buggy.out`): the JS server SDK served a default of `true` for a missing flag
    and for a flag disabled in the flag service, so the risky path ran.
- SDKs "SHOULD" ship an in-memory provider for tests `[FF-2]` Appendix A. The Python and JS server SDKs do:
  `InMemoryProvider` with `InMemoryFlag` in Python, and a `{variants, defaultVariant, disabled}` configuration in JS
  `[FF-16]`.

**Flags and canaries pair: one is the switch, the other is the watch.**
- **Hodgson's canary:** turn a flag on for 1% of users in a consistent cohort, compare key business metrics between
  the cohorts, then widen to everyone `[FF-1]`.
- **Google's SRE Workbook:** flag frameworks "allow you to separate feature launches from binary releases", so a
  misbehaving feature can be disabled "until the next build/release cycle can deploy a new binary" `[FF-15]`.
- **LaunchDarkly's guarded rollouts** attach metrics to a flag rollout `[FF-6]`:
  - a regression is a "statistically significant negative impact" found by sequential testing;
  - it can notify the owner and, optionally, roll the flag back automatically;
  - the rollout also rolls back when too few contexts evaluate the new variation.
- [INFERENCE] For review, this means a risky change behind a flag needs two things before merge: the flag's safe value
  must actually be safe, and a metric must exist that can show the new path regressing. The second is T-62's and
  T-64's subject.

**arbiter today: A8 does not fire on flag code, and the state gate's coverage rule checks only one side.**
- **A8 trigger.** A8's checklist item 2 is "Feature flag or config key added but never read, or read under a different
  name" (`skills/arbiter-review/references/agents/A8.md`). A8 runs only when a unit's path matches `A8_PATH`
  (Dockerfile, helm, k8s, `.tf`, `.env`, `config/`, workflows, Makefile) or an added line matches `A8_LINE` (env var
  reads) (`arbiter/triggers.py`).
  - Measured on six added lines (`a8-trigger/a8_trigger.out`, arbiter-ts at 22a7ed1), A8 stayed silent on all four
    flag-evaluation lines in `src/`: OpenFeature Python, OpenFeature TypeScript, a Go `IsEnabled` call and Hodgson's
    decision-object call.
  - It fired only on an env var read and a `config/` file.
  - So a flag added through a flag SDK in application code gets no A8 review at all.
- **State-gate coverage.** The state gate requires each changed branch body to be executed by a test
  (`statecheck.needed_lines`); an unexecuted one becomes an `arbiter-state-coverage` should-fix finding
  (`arbiter/pipeline.py`). For `pricing.py` it requires lines 12–13, the flag-on body, and not line 14, the flag-off
  fall-through (`state-gate-coverage/needed_lines.out`).
  - A flag-off-only suite misses 12–13, so the gate would flag it.
  - A flag-on-only suite executes everything the gate asks for and leaves line 14 unexecuted (`coverage_on.out`). That
    run reports "2 failed, 1 passed" because it uses the buggy `pricing.py`; coverage records every line a test runs,
    pass or fail, so the failures do not change which lines count as executed.
  - Line 13 is required through branch `b2`, an `IfExp` (`net * 9 // 10 if member else net`). Both arms sit on one
    line, so line coverage cannot tell whether `else net` ran. Any line-based rule, T-63b included, has the same
    blind spot; branch coverage or a mutant (T-55) would see it.
  - Line 14 is the legacy path that a kill switch or a flag-service outage falls back to.

**Piranha's built-in clean-up is uneven across arbiter's languages.**
- **Go:** Polyglot Piranha 0.4.9 replaced `flags.IsEnabled("new-checkout")` with `true` and simplified
  `true && len(cart) > 0` to `len(cart) > 0` (`piranha-cleanup/piranha.out`).
- **Python and TypeScript:** the same seed rule and edge left `if True and cart:` and `if (true && ...)` in place
  (`piranha_py_ts.out`).
- The CLI lists `java, swift, py, kt, go, tsx, ts` `[FF-4]`. [INFERENCE] Python and TS clean-up may need user-written
  cascade rules; this was not tried further.
- After the Go clean-up, the old flag-off test failed (`go_test_after.out`) until it was deleted
  (`go_test_after_fix.out`). Piranha's paper names exactly this obsolete-test problem `[FF-3]` §3.

## 4. Tools and current practice

Metadata `[FF-17]` as of 2026-12-12.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| OpenFeature spec + SDKs | Python, JS/TS, Go, Rust (and others) | Vendor-neutral evaluation API; typed calls with required defaults; hooks; in-memory provider for tests | spec 1,309★; python-sdk v0.11.0 (2026-11-30); go-sdk v1.20.1 (2026-12-05); js-sdk 293★, Angular SDK v1.3.2 (2026-09-09) is the latest GitHub release (server SDK 1.23.0 on npm); rust-sdk v0.3.0 (2026-03-02); CNCF | `[FF-2]` `[FF-16]` |
| flagd | any via OpenFeature | OpenFeature-native flag daemon reading flag definitions from files | 1,036★, v0.19.0 (2026-11-17), open-feature | `[FF-17]` |
| Unleash | server + SDKs incl. Python, Node, Go, Rust | Flag service with flag types, expected lifetimes, stale marking, naming patterns, unknown-flag checker | 14,376★, v8.4.0 (2026-12-10), AGPL-3.0 | `[FF-5]` |
| LaunchDarkly + ld-find-code-refs | SDKs in all four; scanner is language-agnostic | Commercial flag service; guarded rollouts with automatic rollback; CI scanner pushing flag references for archive checks | ld-find-code-refs 63★, v2.18.4 (2026-10-22) | `[FF-6]` `[FF-7]` |
| Polyglot Piranha | Go, Python, TS/TSX, Java, Kotlin, Swift | Rule-graph code rewriter for stale flag removal; full clean-up cascade observed in Go only (§3) | 2,553★, PyPI 0.4.9, Uber; wheels up to CPython 3.12 here | `[FF-3]` `[FF-4]` |
| TS-Detector | six languages | Detects toggle usage patterns (Spread, Nested, Dead, Mixed, Enum) | research tool; not run | `[FF-13]` |

Flipt (4,962★) and GrowthBook (8,712★) are other open-source flag services `[FF-17]`. Their docs were not read.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | Decide whether a risky change ships behind a flag. If it does, record the flag's name, kind (release, experiment, ops, permission), safe default, owner, expiry and removal issue `[FF-1]` `[FF-3]` §6 `[FF-5]` | planner skill, forge spec (devrem): proposed "Rollout" field in the issue template (T-63d) | none in arbiter-ts (`skills/e2e-design` inputs have no flag field); devrem's planner skill lives outside this repo and was not checked |
| Design review | Check that the toggle point sits where the context is available (edge for per-request flags, core for technical ones), that decisions go through one decision object, and that long-lived flags use a strategy instead of scattered `if`s `[FF-1]` | EGM-style fresh review (T-49, T-50) | none |
| Implement | Legacy behaviour on "off"; the default value is the safe value; the flag is read in the condition, not stored and reused; one flag means one thing, never reused `[FF-1]` `[FF-2]` `[FF-3]` `[FF-8]` | rulebook, go/rust engineers (devrem); `ts-review`/`python-review` canon | `skills/arbiter-review/references/agents/A6d.md` item 5 covers boolean *parameters* (flag arguments), a different concept |
| Code review | A flag added in code: is the key defined, is the default safe, are both sides tested, is the kind/owner/expiry recorded? A flag removed: are all references, the dead branch and the obsolete flag-state tests gone, and is the name retired, not reused? | A8 (trigger widened, checklist extended: T-63a, T-63c); state gate coverage (T-63b); optional registry gate (T-63e); verifier and proof agent replay with an in-memory provider | A8 item 2 (`agents/A8.md`), but its trigger misses SDK calls (`a8-trigger/a8_trigger.out`); state gate requires the flag-on body only (`state-gate-coverage/`) |
| Test | Run the tests in the production configuration, with the flags about to be released on, and with them off; inject a missing or disabled flag to check the fall-back `[FF-1]` `[FF-2]` | e2e-design (flag state as a partition and an unhappy class), e2e-judge, test-engineer (devrem) | `skills/e2e-design/references/techniques.md` (flag as an E2E partition and config-matrix dimension); `unhappy.md` lists "feature flag off" only as an `[INFERENCE]` extra class |
| Release | Turn the flag on for a cohort, watch the metrics, widen or roll back automatically; keep a rollback path that does not need a deploy `[FF-1]` `[FF-6]` `[FF-15]` | A8 (deploy order), forge release step (devrem); T-64 canary | A8 item 4 (deploy order) |
| Operate | Kill switches stay; temporary flags show up as stale after their expected lifetime and are removed (Piranha, LLM clean-up, code references) `[FF-3]` `[FF-5]` `[FF-7]` `[FF-12]` | runtime traces and metrics (T-61, T-62); flag service; scheduled clean-up jobs | n/a in arbiter: arbiter reviews diffs, so it never sees a flag that stays untouched. The stale-flag inventory lives in the flag service `[FF-5]` `[FF-7]` |

## 6. Relation to the other booked topics

- **T-64 Canary releases.** The closest relative. A flag at a percentage is a canary at the feature level `[FF-1]`,
  and guarded rollouts add metric gates and rollback `[FF-6]`. T-64 owns what review requires before a rollout. This
  file owns the flag's own contract: the default, both states, and removal.
- **T-62 Metrics / SLOs.** A guarded rollout needs a regression metric `[FF-6]`. A flag guarding a risky path without
  one leaves the rollback blind [INFERENCE].
- **T-61 Observability traces.** [INFERENCE] Recording which flag value a request saw would let runtime evidence say
  which side ran. OpenFeature hooks run before and after every evaluation `[FF-2]` §4, but no OpenFeature telemetry
  convention was read here.
- **T-55 Mutation testing.** [INFERENCE] Flipping a flag's default, or replacing `get_boolean_value(...)` with
  `True`/`False`, is a natural mutant. A suite that kills it tests both sides. That would be a stronger check than T-63b's
  line coverage.
- **T-38 / T-56 state gate and TLA+.** A flag value read in several methods is a state variable. The state gate's
  coverage rule is where T-63b lands. Knight's repurposed flag is a two-meaning state that a model would expose only if
  both deployments were modelled [INFERENCE].
- **T-52 Property-based tests.** The flag state can be one more generated input, so properties must hold in both
  states [INFERENCE].
- **T-54 Contract tests.** A flag that changes a wire format needs contract tests in both states [INFERENCE].
- **e2e-design / e2e-judge.** Flag state is already an E2E partition (`techniques.md`). T-63b-style evidence would make
  "flag off" a required unhappy class whenever a requirement names a flag.

## 7. Proposals

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| T-63a | A8 fires on flag-evaluation calls and checks the default, the key and the metadata | adopted (T-68) | Measured: A8 silent on 4 of 4 flag-SDK lines (`a8-trigger/a8_trigger.out`); OpenFeature returns the default silently on a missing or disabled flag `[FF-2]` 1.4.10, 1.4.11, shown in `ts-safe-default/buggy.out` and `flag-registry/typo_demo.out`; "legacy when off" convention `[FF-1]`; default-value practice `[FF-9]`. Size: 6 trigger lines, 2 runnable defects | `arbiter/triggers.py` (`A8_LINE` gains OpenFeature `get_*_value`/`get*Value`/`*_details` and common `isEnabled`/`IsEnabled` calls); `agents/A8.md` new item: "a new flag read whose default enables the new or risky path; a flag key read in code but absent from a checked-in flag registry" | Cheapest decider: one seeded TS case (`ts-safe-default` as base plus change) with `expected.json` on the `true` default; run A8 before and after the trigger change and compare recall and precision on the existing seeded suite |
| T-63b | State gate requires both sides of a flag branch | adopted (T-68) | Measured: `needed_lines` = flag-on body only (`state-gate-coverage/needed_lines.out`); a flag-on-only suite leaves the fall-back line 14 unexecuted with no finding (`coverage_on.out`); "test both states" `[FF-1]`; Piranha's tests annotated per treatment `[FF-3]` §6. Size: one function, two coverage runs | `statecheck.needed_lines`: when a changed `If`/`if_statement` condition contains a flag-evaluation call, also require the first line after the branch (or its `else`) | Cheapest decider: a unit test in `tests/test_statecheck.py` on `pricing.py` asserting line 14 is needed, then the seeded suite to count new `arbiter-state-coverage` findings that are false positives |
| T-63c | Flag-removal and flag-reuse review rule | proposed | Anecdote with a regulator's record: Knight's repurposed flag and dead code, $460M `[FF-8]` ¶¶13–16; reuse warning `[FF-5]`; obsolete flag tests `[FF-3]` §3, shown in `piranha-cleanup/go_test_after.out`. Size: 1 incident, 1 runnable example | `agents/A8.md` (or A6d for the dead branch): "a removed flag leaves a reference, its dead branch, or a test pinned to the removed state; a flag key reused with a new meaning (grep history for the key)" | Cheapest decider: two seeded cases, (1) removal that keeps the flag-off test, (2) a new feature reading a key that the base used for something else; measure A8 recall |
| T-63d | Rollout field in planner/forge issues for risky changes | proposed | Practice, not measured in arbiter: owner and expiry at creation `[FF-3]` §6; removal task on creation `[FF-1]`; removals lag additions by 13–35% `[FF-11]`; Chrome clean-up campaign faded after 4 releases `[FF-10]`. Size: none measured here | devrem planner issue template ("Rollout: flag, kind, safe default, owner, expiry, removal issue") and forge release step (opens the removal issue) | Cheapest decider: use the field on the next 5 forge issues that add a flag; after 8 weeks count flags whose removal issue is closed |
| T-63e | Deterministic flag-registry check when the repo has a registry | proposed (low priority) | Measured on a toy repo: a stdlib checker finds an unknown key, an expired release flag still read, and a flag with no owner or expiry (`flag-registry/buggy.out`); Unleash runs an unknown-flag checker at run time `[FF-5]`; Hodgson's "time bombs" `[FF-1]`. Size: 1 toy repo | `arbiter/gates.py` as an E1 tool gate, only when a known registry file exists (for example a flagd JSON file) | Cheapest decider: count how many repos in the seeded, Martian and SWR-Bench sets check in a flag registry. If none do, drop it and keep T-63a's grep-based check |

Not proposed: running Piranha or an LLM clean-up inside arbiter. arbiter reviews diffs and does not write them. The
clean-up belongs to a scheduled devrem job fed by the flag service's stale list `[FF-3]` `[FF-12]`. Piranha's Python
and TS cascades also did not run in this test (§3).

## 8. Risks and open questions

- **Precision of a flag trigger.** `isEnabled`-style names also appear in permission and config code that is not a
  feature flag. T-63a's seeded run must measure the false positives before it is adopted. TS-Detector's 66.6–86.4%
  true-positive rates `[FF-13]` suggest that pattern detection is imperfect.
- **Which default is "safe" is a product decision.** For a kill switch whose "on" means "disable", the safe default may
  be `true`: Unleash lets a child flag depend on its parent being *disabled*, for a parent used as a kill switch with "inverted enabled/disabled logic" `[FF-5]`. A8 must cite the flag's stated kind or contract,
  not assume `false` [INFERENCE].
- **Both-state coverage grows with flag combinations** `[FF-1]`. T-63b asks only for each changed branch's two sides, not
  for combinations, which follows Hodgson's advice that most flags do not interact `[FF-1]`.
- **Flags outside the diff.** arbiter cannot see the production flag value or the flag service's stale list. Operate
  stays outside arbiter.
- **Evidence size.** Every arbiter-side result here comes from toy examples. No study measures review recall on flag
  defects. The DoorDash and Piranha numbers measure clean-up, not review.
- **Open:** does any repo in arbiter's eval sets use OpenFeature or a vendor SDK? This decides how much T-63a and T-63e
  are worth. Not checked.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| FF-1 | Feature Toggles (aka Feature Flags) | Pete Hodgson / martinfowler.com | 2017-10-09 (rev.) | https://martinfowler.com/articles/feature-toggles.html | full |
| FF-2 | OpenFeature Specification: Flag Evaluation, Hooks, Types, Appendix A | OpenFeature (CNCF) | main branch, 2026-12-12 | https://github.com/open-feature/spec/tree/main/specification | docs page |
| FF-3 | Piranha: Reducing Feature Flag Debt at Uber (ICSE-SEIP 2020) | Ramanathan, Clapp, Barik, Sridharan | 2020 | https://manu.sridharan.net/files/ICSE20-SEIP-Piranha.pdf (doi:10.1145/3377813.3381350) | full |
| FF-4 | PolyglotPiranha README and POLYGLOT_README | Uber | 2026-10-20 (last push) | https://github.com/uber/piranha | README |
| FF-5 | Feature flags (concepts) | Unleash | 2026-12-12 | https://docs.getunleash.io/concepts/feature-flags | docs page |
| FF-6 | Guarded rollouts | LaunchDarkly | 2026-12-12 | https://launchdarkly.com/docs/home/releases/guarded-rollouts | docs page |
| FF-7 | Code references | LaunchDarkly | 2026-12-12 | https://launchdarkly.com/docs/home/flags/code-references | docs page |
| FF-8 | In the Matter of Knight Capital Americas LLC, Release No. 34-70694 | U.S. SEC | 2013-10-16 | https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf | full (¶1, ¶¶12–17 used) |
| FF-9 | Software Development with Feature Toggles: Practices used by Practitioners | Mahdavi-Hezaveh, Dremann, Williams | 2019 (arXiv v2) | https://arxiv.org/abs/1907.06157 | abstract |
| FF-10 | Feature Toggles: Practitioner Practices and a Case Study (MSR 2016) | Rahman, Querel, Rigby, Adams | 2016 | https://users.encs.concordia.ca/~pcr/paper/Rahman2016MSR.pdf | abstract, §4.2, Table 1 |
| FF-11 | Feature Toggle Dynamics in Large-Scale Systems: Prevalence, Growth, Lifespan, and Benchmarking | Tërnava | 2026-04-17 | https://arxiv.org/abs/2604.15872 | abstract |
| FF-12 | Automating Feature Flag Cleanup at Scale with Multi-Agent LLM Systems: An Industrial Experience at DoorDash | Chandratre, Datar | 2026-10-22 | https://arxiv.org/abs/2610.31351 | abstract |
| FF-13 | TS-Detector: Detecting Feature Toggle Usage Patterns | Rahman, Fei, Sharma, Roy | 2025-05-08 | https://arxiv.org/abs/2505.05326 | abstract |
| FF-14 | How the adoption of feature toggles correlates with branch merges and defects in open-source projects? | Prutchi, Campos Junior, Murta | 2020 (arXiv v4) | https://arxiv.org/abs/2007.05760 | abstract |
| FF-15 | Canarying Releases (The Site Reliability Workbook) | Google | n.d. | https://sre.google/workbook/canarying-releases/ | docs page (one section) |
| FF-16 | OpenFeature Python SDK docs; JS SDK server README and `flag-configuration.ts`; openfeature.dev home page | OpenFeature | 2026-12-12 | https://openfeature.dev/docs/reference/sdks/server/python/ ; https://github.com/open-feature/js-sdk | docs page (via Context7) |
| FF-17 | GitHub repository and release metadata (spec, SDKs, flagd, Unleash, ld-find-code-refs, piranha, flipt, growthbook) | GitHub API | 2026-12-12 | https://api.github.com/repos/ | metadata |
| FF-18 | Polyglot Piranha paper (PLDI 2024), cited by `[FF-4]` | authors not verified | 2024 | https://dl.acm.org/doi/10.1145/3656429 | not read: HTTP 403 |
