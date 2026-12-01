# Clean code, OOP, design patterns and explicit state: what has evidence, what is preference

Date: 2026-12-01. Keys: `[CE-n]`. Purpose: context for planning (a) an evidence tier on the rulebook, (b) a
hardened run (review, then enforced refactor, then preference refactor), (c) a state-machine step in review.

**Reading depth.** Abstracts only, unless marked. `[memory]` = the source page could not be fetched (403) and the
claim is recalled, not re-read; verify before quoting it elsewhere. No paper's full text was read.

## 1. Sources

| Key | Source | What it measured | Result |
|---|---|---|---|
| CE-1 | [Does Code Cleanliness Affect Coding Agents?](https://arxiv.org/abs/2605.20049) (2026) | 6 repo pairs equal in architecture and behaviour, differing in static-analysis violations and cognitive complexity; 33 tasks, 660 Claude Code trials | Pass rate unchanged. Clean side: 7–8% fewer tokens, 34% fewer file revisits |
| CE-2 | [Is Agent Code Less Maintainable Than Human Code?](https://arxiv.org/abs/2606.21804) (CodeThread, EMNLP 2026) | 4 frontier agents, 4 benchmarks; a follow-up task on top of agent code vs human code | Resolve rate up to 13.1% lower on agent code. Traditional maintainability metrics do not explain it; changed input validation and error handling, code size and task difficulty do |
| CE-3 | [SlopCodeBench](https://arxiv.org/abs/2603.24755) (2026) | 15 agents extend their own solutions over 196 checkpoints | Structural erosion (concentrated complexity) rises in 77% of trajectories, verbosity in 75.5%; agent code 2.3x more verbose and 2.0x more eroded than 473 human Python repos. Quality guidance in the prompt cuts the initial level by up to a third but not the degradation rate |
| CE-4 | [Code for Machines, Not Just Humans](https://arxiv.org/abs/2601.02200) (2026) | 5,000 Python competitive-programming files, LLM refactoring | Higher CodeHealth (a human-comprehension metric) is associated with behaviour preserved after AI refactoring |
| CE-5 | [How Does Naming Affect LLMs on Code Analysis Tasks?](https://arxiv.org/abs/2307.12488); [Face/Off](https://arxiv.org/abs/2609.26388) (2026) | Identifiers anonymised or made misleading, structure kept | Performance falls as name information is removed; misleading names pull outputs toward the name's meaning |
| CE-6 | [Debt Behind the AI Boom](https://arxiv.org/abs/2603.28592) (2026) | 302.6k AI-authored commits, 6,299 repos | 89.3% of AI-introduced issues are code smells; 22.7% still present at the latest revision |
| CE-7 | [How Much Static Structure Do Code Agents Need?](https://arxiv.org/abs/2606.26979) (2026) | Call and inheritance topology injected as comments, Codex on SWE-bench | Function localization +2.2 pp, 1.6 fewer rounds, run-to-run variance roughly halved, Pass@1 +3.4 pp on medium repos, about 10% more input tokens |
| CE-8 | [Constraint Decay](https://arxiv.org/abs/2605.06445) (2026) | 100 backend tasks, 8 web frameworks, structural constraints added step by step | Assertion pass rate falls 27.28 points on average from baseline to fully specified. Mid-tier models do well in minimal, explicit frameworks (Flask) and worse in convention-heavy ones (FastAPI, Django) |
| CE-9 | [ClassEval](https://arxiv.org/abs/2308.01861) (ICSE 2024); [RealClassEval](https://arxiv.org/abs/2510.26130) | Class-level Python generation | All models much worse on classes than on standalone functions; 25–34% correct on real-world classes, 84% of failures are AttributeError, TypeError, AssertionError |
| CE-10 | [Do Code LLMs Understand Design Patterns?](https://arxiv.org/abs/2501.04835) (2025) | Recognition, comprehension and generation of patterns | Models often generate code that conflicts with the project's patterns; biases reduce reliability |
| CE-11 | Wedyan and Abufakher, [Impact of design patterns on software quality: a systematic literature review](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/iet-sen.2018.5446) (IET Software 2020) | Review of primary studies on patterns and quality attributes | Abstract: results are "contradictive and hard to compare"; documenting pattern instances helps maintenance tasks |
| CE-12 | Prechelt et al., [A Controlled Experiment in Maintenance Comparing Design Patterns to Simpler Solutions](https://www.computer.org/csdl/journal/ts/2001/12/e1134/13rRUy3gn97) (TSE 2001), with replications in 2004 and 2016 | Professionals maintain a pattern version and a simpler version of the same program | `[memory]` Patterns were neutral or helpful in most tasks, but in some the simpler solution was maintained faster and with fewer errors |
| CE-13 | Wiedenbeck et al., [comprehension of object-oriented and procedural programs by novices](https://www.sciencedirect.com/science/article/abs/pii/S0953543898000290) (1999) | Novices answer questions about OO and procedural versions | `[memory]` No difference on short programs; procedural readers did better on longer ones |
| CE-14 | Palomba et al., [On the diffuseness and the impact on maintainability of code smells](https://link.springer.com/article/10.1007/s10664-017-9535-z) (EMSE 2018); [Causal or Correlational?](https://dl.acm.org/doi/10.1145/3744916.3787786) (ICSE 2026) | Smelly classes vs change- and fault-proneness | `[memory]` Smelly classes change and fail more often (correlational). The 2026 cohort study tests whether that is causal; its result was not read |
| CE-15 | Newcombe et al., [Use of Formal Methods at Amazon Web Services](https://lamport.azurewebsites.net/tla/formal-methods-amazon.pdf) (2014); [A Decade of Industrial TLA+ Practice](https://arxiv.org/abs/2411.13722) (2024) | TLA+ on S3, DynamoDB and other systems; 16 industrial papers | `[memory]` Model checking found design bugs that testing and review missed, one needing a 35-step trace |
| CE-16 | Davis et al., [eXtreme Modelling in Practice](https://arxiv.org/abs/2006.00915) (MongoDB, VLDB 2020) | Keeping a TLA+ spec and the implementation in step | Trace-checking the server against an abstract spec was impractical; generating test cases from the model worked |
| CE-17 | [Specula](https://arxiv.org/abs/2607.25333) (Microsoft Research and others, 2026) | Coding agents write TLA+ specs and invariants from system code, then model-check | 48 open-source system projects, 249 bugs. Targets concurrent and distributed code |
| CE-18 | [Agentic Model Checking](https://arxiv.org/abs/2605.21434) (2026); [COBALT-TLA](https://arxiv.org/abs/2604.12172) (2026) | "Agents propose, solvers verify"; LLM writes a bounded spec, the checker's trace is fed back | Confirmed defects in heavily tested software; counterexamples are validated by deterministic replay |
| CE-19 | [ProtocolGPT](https://arxiv.org/abs/2405.00393) (2024) | LLM infers state machines from protocol implementation source | Precision over 90% on 6 implementations; with fuzzing, coverage +20% and two 0-days |
| CE-20 | Lütke on the Founders podcast (2026-11-22); [his post](https://x.com/tobi/status/2125277893223940424) | The "find implicit state machines, build a TLA model" playbook | Anecdote. The prompt is credited to Steve Ruiz (tldraw), 2026-10-31. One user reports "10+ bugs" from a skill built on it. "A thousand bugs" has no data behind it |

## 2. Practices by evidence tier

**Tier A: measured effect on agents, or on defects, in a study above.** These become the enforced set.

| Practice | Evidence | Rulebook rules it covers (provisional) |
|---|---|---|
| Informative, truthful names | CE-5 (strong) | R16, R20, R28, R57, R69 |
| No duplication, no verbosity | CE-3, CE-6 | R12, R48, R54, R71 |
| No concentrated complexity (long functions, deep nesting) | CE-3, CE-1, CE-4 | R63, R72, the MA-03 measured facts |
| Validation and error handling at the source, kept intact by later edits | CE-2 (the clearest signal in that study) | R3, R13, R31, R89 |
| Explicit state: closed sets as enums, exclusive fields as a discriminated union, exhaustive `match` with a fallback | CE-17, CE-19 (indirect: the bugs live in implicit state) | R23, R47, R52, R67, R70 |
| Statically navigable structure: import from the defining module, no dynamic attribute access, no module-level mutable state | CE-7 (indirect: static topology makes agent navigation more reliable) | R74, R79, R90 |
| Type annotations, no `Any` | CE-9 (most class-level failures are attribute and type errors a checker catches). Agent-specific benefit of annotations was not found in a paper | R11, R46 |

**Tier B: evidence exists but is mixed, correlational, or about humans only.** Preference set, with a note.

| Practice | Evidence |
|---|---|
| Design patterns (Factory, Strategy, Observer, Facade) | CE-11: contradictory results. CE-12: sometimes the simpler solution wins. CE-10: models misapply project patterns. No study tests patterns against agent effectiveness |
| OOP over free functions | No paper found that classes improve agent or human outcomes over well-named modules of functions. CE-9: models write classes worse than functions. CE-13: no comprehension gain for novices. CE-7 supports explicit structure in general, not classes specifically |
| High cohesion, low coupling; avoiding God classes | CE-14: correlated with change- and fault-proneness; causality open |
| "Agents love rules but not abstractions" (CE-20) | Consistent with CE-8 (convention-heavy frameworks hurt) and CE-3 (prompt guidance is weak, so rules must be checked, not requested). An opinion, not a finding |

**Tier C: owner convention, no study.** Preference set. Layout homes (R4, R14, R22, R38), formatting (R30, R37,
R41), docstring form (R24, R56, R82, R84), PEP 695 only (R27), `StrEnum` value style (R32), classmethod factories
(R5, R33, R62), and the remaining rules until someone maps them.

The owner's reason for OOP (a class names an entity and its role, a namespace shows what exists) is a hypothesis CE-5
and CE-7 make plausible and nothing tests. It can be tested here: the minimal-pair method of CE-1, with the
refactorer producing the clean side (ledger E-16).

## 3. The state-machine claim, curated

- **TLA+** is a language for writing a small abstract model of a system (its variables, the allowed steps, the
  properties that must always hold). Its checker, TLC, visits every reachable state of that model and prints the
  shortest step sequence that breaks a property.
- **What holds.** Bugs concentrate in state that is implicit: several boolean flags, a status string compared in many
  places, an order of calls nobody wrote down. Model checking finds such bugs where tests and review do not (CE-15),
  and agents can now write the models themselves (CE-17, CE-18, CE-19).
- **What does not hold as stated.**
  - "Render all reachable state" is possible for a bounded model of one state machine, not for a whole program: the
    state count explodes.
  - A bug in the model is not yet a bug in the code. CE-16 found keeping model and code in step is the hard part, and
    CE-18 validates every counterexample by replay. Lütke's own weekend project shows the same gap from the other
    side: its tests passed because the in-memory store behaved differently from real S3 (reported in the pasted
    summary; the review by Kelly Sommers was not located).
  - Code review is not a weaker formal verification. Review also judges intent, design and requirements, which no
    model checker sees.
  - Published results are on concurrent and distributed system code. Nothing measured it on ordinary business code.
- **Fit with arbiter.** Arbiter already refuses to block without an executed proof (rungs E3/E4). A model-checker
  counterexample is a proof plan: a concrete step sequence the proof agent replays as a test. So the step is
  "extract, enumerate, replay", and the model checker is optional.

## 4. What to plan (not built)

1. **Evidence tier on the rulebook (ledger MA-09).** Each `rule.md` gains a front-matter key `evidence` with value
   `enforced` or `preference`, plus the `[CE-n]` keys that justify `enforced`. `replay.py` validates an exact key
   set (`KEYS`), so it changes with it. The per-rule assignment in §2 is provisional: 22 rules mapped, the rest
   default to `preference` until the owner signs each one off.
2. **Hardened run (ledger A-19).** Fixed order: (1) review for behaviour, including the state step; (2) refactor,
   enforced tier: every hit is fixed or the run fails with the reason; (3) refactor, preference tier: tailoring,
   `needs-owner` allowed, never fails the run. The refactorer needs `--tier enforced|preference`; review hands off
   through the existing `report.json` `refactor` field (R-10).
3. **State step in review (ledger T-38).** For each changed unit:
   - deterministic candidates from `ast`: a class or module with two or more boolean or `Optional` status attributes
     written in more than one method; a string or enum status compared against literals in two or more places; an
     `if`/`elif`/`match` on a status with no fallback; a method whose precondition is another method having run;
   - a model pass writes the machine down: states, events, transitions, invariants, in JSON;
   - enumerate reachable states with a breadth-first search in Python (small machines need no TLC; TLC needs Java
     and is a later option for concurrent code);
   - report unreachable states, state combinations no invariant allows, and events with no transition from a
     reachable state; each becomes a finding with the event sequence as its `proof_plan`, confirmed by the proof
     agent as a test before it can block.
4. **Pattern opportunities (ledger R-11).** Triggered by a smell, never by the absence of a pattern: an `isinstance`
   ladder or near-clone calls suggest dispatch or Strategy (R53, R67, R71); a constructor that branches on a kind
   suggests a factory classmethod (R5, R62); the same subsystem call sequence in three or more callers suggests a
   Facade; a hand-rolled callback list suggests Observer. Preference tier by the evidence in §2.
5. **Measure the rulebook itself (ledger E-16).** Minimal pairs: a repo before and after the refactorer, the same
   follow-up tasks, compare pass rate, tokens and file revisits. Run it per tier, so the enforced and preference
   sets each get their own number.
