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
| CE-21 | [Not All Agents Are Equal: Code Quality and Post-Merge Maintenance Across Five Autonomous Coding Agents in the Wild](https://arxiv.org/abs/2609.17598) | abstract only | abstract only |
| CE-22 | [A Large-Scale Comprehensive Measurement of AI-Generated Code in Real-World Repositories](https://arxiv.org/abs/2603.27130) | abstract only | abstract only |
| CE-23 | [RefactorBench: Evaluating Stateful Reasoning in Language Agents Through Code](https://arxiv.org/abs/2503.07832) | abstract only | abstract only |
| CE-24 | [SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring](https://arxiv.org/abs/2602.03712) | abstract only | abstract only |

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

## 5. Verbatim abstracts

Fetched from the arXiv API on 2026-12-01; whitespace runs collapsed, nothing else changed.

### [CE-1] arXiv:2605.20049 — Does Code Cleanliness Affect Coding Agents? A Controlled Minimal-Pair Study

Priyansh Trivedi; Olivier Schmitt. Published 2026-05-19. https://arxiv.org/abs/2605.20049

> As autonomous coding agents see rapid adoption, their evaluation has primarily focused on task completion rates holding the target codebase fixed. This leaves a critical question unanswered: does the structural and stylistic quality, or ``cleanliness'' of the underlying code affect an agent's ability to navigate and modify it? To isolate the effect of code cleanliness from agent capability, we introduce an evaluation protocol built around minimal pairs: repositories that match on architecture, dependencies, and external behaviour, but differ on static-analysis rule violations and cognitive complexity. The pairs are constructed in both directions, by agent pipelines that either degrade a clean repository or clean a messy one. We author 33 tasks across six such pairs, evaluated through hidden tests at the application's public surface. Across 660 trials with Claude Code, code cleanliness does not change the agent's pass rate. However, it substantially alters the agent's operational footprint: agents working on cleaner code use 7 to 8% fewer tokens and reduce file revisitations by 34%. Our findings suggest that traditional maintainability principles remain highly relevant in the era of AI-driven development, shaping the computational cost and navigational efficiency of coding agents. Code cleanliness joins model choice, harness, and prompting as a factor that materially affects agent behaviours.

### [CE-2] arXiv:2606.21804 — Is Agent Code Less Maintainable Than Human Code?

Shaswat Patel; Betty Li Hou; Arun Purohit; Kai Xu; Jane Pan; He He; Valerie Chen. Published 2026-06-19. https://arxiv.org/abs/2606.21804

> Maintainability is a core dimension of software engineering, shaping how code is written, reviewed, and developed over time. While coding agents have demonstrated strong performance on single-issue tasks, it remains unclear how maintainable their code is when future agents build on top of it, potentially leading to compounding downstream effects. We investigate how agent code compares to human code in these maintenance settings, presenting CodeThread, a framework to construct controlled experiments from repository-level coding benchmarks. Applying CodeThread to four frontier coding agents and four benchmarks, we find that agents are less effective at resolving tasks when building on agent code compared to human code, with task resolve rate drops of up to 13.1%. Regression analysis reveals that many traditional software engineering maintainability metrics do not explain this difference. Instead, the clearest signals are subtler behavioral differences in agent code, such as changes to input validation and error handling, along with differences in downstream code size and task difficulty. These findings highlight the need to evaluate these systems not only by immediate task resolution but also by code maintainability, and point to potential sources of downstream errors introduced by agent code.

### [CE-3] arXiv:2603.24755 — SlopCodeBench: Benchmarking How Coding Agents Degrade Over Long-Horizon Iterative Tasks

Gabriel Orlanski; Devjeet Roy; Alexander Yun; Changho Shin; Alex Gu; Albert Ge; Dyah Adila; Nicholas Roberts; Frederic Sala; Aws Albarghouthi. Published 2026-03-25. https://arxiv.org/abs/2603.24755

> Software development is iterative, yet agentic coding benchmarks hide design issues through their single-shot setup. Recent iterative benchmarks attempt to remedy this but heavily constrain an agent's design decision space, making it impossible to faithfully measure how their decisions shape future extensions. We introduce SlopCodeBench, a benchmark of 36 problems and 196 checkpoints where agents repeatedly extend their own solutions. Unlike prior iterative benchmarks, our evolving specifications demand architectural decisions but leave internal structure to the agent. We measure two forms of degradation: structural erosion (concentrated complexity) and verbosity (redundant code). Evaluating 15 coding agents across open and closed models, we find that no agent fully solves any problem end-to-end, and the best agent passes 14.8% of checkpoints. Quality degrades across checkpoints, with structural erosion rising in 77% of trajectories and verbosity in 75.5%. Compared to 473 open-source Python repositories, agent code is 2.3x more verbose and 2.0x more eroded, and the human repositories degrade less often and by smaller margins across their git histories. Explicit quality guidance reduces initial verbosity and erosion by up to a third, without affecting degradation rates. SlopCodeBench provides the first measurement of code degradation under iterative extension, revealing that agents pass checkpoints while producing code that erodes and bloats with each turn.

### [CE-4] arXiv:2601.02200 — Code for Machines, Not Just Humans: Quantifying AI-Friendliness with Code Health Metrics

Markus Borg; Nadim Hagatulah; Adam Tornhill; Emma Söderberg. Published 2026-01-05. https://arxiv.org/abs/2601.02200

> We are entering a hybrid era in which human developers and AI coding agents work in the same codebases. While industry practice has long optimized code for human comprehension, it is increasingly important to ensure that LLMs with different capabilities can edit code reliably. In this study, we investigate the concept of ``AI-friendly code'' via LLM-based refactoring on a dataset of 5,000 Python files from competitive programming. We find a meaningful association between CodeHealth, a quality metric calibrated for human comprehension, and semantic preservation after AI refactoring. Our findings confirm that human-friendly code is also more compatible with AI tooling. These results suggest that organizations can use CodeHealth to guide where AI interventions are lower risk and where additional human oversight is warranted. Investing in maintainability not only helps humans; it also prepares for large-scale AI adoption.

### [CE-5] arXiv:2307.12488 — How Does Naming Affect LLMs on Code Analysis Tasks?

Zhilong Wang; Lan Zhang; Chen Cao; Nanqing Luo; Xinzhi Luo; Peng Liu. Published 2023-07-24. https://arxiv.org/abs/2307.12488

> The Large Language Models (LLMs), such as GPT and BERT, were proposed for natural language processing (NLP) and have shown promising results as general-purpose language models. An increasing number of industry professionals and researchers are adopting LLMs for program analysis tasks. However, one significant difference between programming languages and natural languages is that a programmer has the flexibility to assign any names to variables, methods, and functions in the program, whereas a natural language writer does not. Intuitively, the quality of naming in a program affects the performance of LLMs in program analysis tasks. This paper investigates how naming affects LLMs on code analysis tasks. Specifically, we create a set of datasets with code containing nonsense or misleading names for variables, methods, and functions, respectively. We then use well-trained models (CodeBERT) to perform code analysis tasks on these datasets. The experimental results show that naming has a significant impact on the performance of code analysis tasks based on LLMs, indicating that code representation learning based on LLMs heavily relies on well-defined names in code. Additionally, we conduct a case study on some special code analysis tasks using GPT, providing further insights.

### [CE-5] arXiv:2609.26388 — On the Lexical Superstition of Large Language Models for Code Comprehension: Re-evaluation on Code of Low Lexical Quality

Xin Shen; San-Zhuo Xi; Yali Du; Ming Li. Published 2026-09-22. https://arxiv.org/abs/2609.26388

> Recent advances in large language models (LLMs) have made them widely used for code-related tasks. Identifier names are statistically informative in naturally occurring code, but their information is not always reliable. We investigate whether current LLMs assign disproportionate weight to lexical cues when renaming preserves program structure. We introduce Face/Off, a semantics-preserving identifier-renaming framework, and evaluate progressive naming conditions across multiple models and code-comprehension tasks. Within this framework, lexical overemphasis is pervasive across the evaluated models and primary tasks: performance generally decreases as identifier information is removed or made misleading, and outputs are often directed toward the meanings suggested by misleading names. The pattern persists under representative prompt- and fine-tuning-based interventions, suggesting that lexical overemphasis is an entrenched problem. A type-inference control confirms a boundary: naming effects are smaller when the answer is locally recoverable without the target name. These results do not imply that identifiers are unhelpful; rather, they reveal a systematic vulnerability in how current LLMs balance lexical cues against program structure. Our findings motivate evaluations and modeling methods that preserve the benefits of natural code regularities while keeping conclusions grounded in accurate, formalized code semantics.

### [CE-6] arXiv:2603.28592 — Debt Behind the AI Boom: A Large-Scale Empirical Study of AI-Generated Code in the Wild

Yue Liu; Ratnadira Widyasari; Yanjie Zhao; Ivana Clairine Irsan; Junkai Chen; David Lo. Published 2026-03-30. https://arxiv.org/abs/2603.28592

> AI coding assistants are now widely used in software development. Software developers increasingly integrate AI-generated code into their codebases to improve productivity. Prior studies have shown that AI-generated code may contain code quality issues under controlled settings. However, we still know little about the real-world impact of AI-generated code on software quality and maintenance after it is introduced into production repositories. In other words, it remains unclear whether such issues are quickly fixed or persist and accumulate over time as technical debt. In this paper, we conduct a large-scale empirical study on the technical debt introduced by AI coding assistants in the wild. To achieve that, we built a dataset of 302.6k verified AI-authored commits from 6,299 GitHub repositories, covering five widely used AI coding assistants. For each commit, we run static analysis before and after the change to precisely attribute which code smells, correctness issues, and security issues the AI introduced. We then track each introduced issue from the introducing commit to the latest repository revision to study its lifecycle. Our results show that we identified 484,366 distinct issues, and that code smells are by far the most common type, accounting for 89.3% of all issues. Between 7.5% and 14.8% of each assistant's commits introduce at least one issue. More importantly, 22.7% of tracked AI-introduced issues still survive at the latest version of the repository. These findings show that AI-generated code can introduce long-term maintenance costs into real software projects and highlight the need for stronger quality assurance in AI-assisted development.

### [CE-7] arXiv:2606.26979 — How Much Static Structure Do Code Agents Need? A Study of Deterministic Anchoring

Zhihao Lin; Mingyi Zhou; Yizhuo Yang; Li Li. Published 2026-06-25. https://arxiv.org/abs/2606.26979

> LLM-based code agents navigate repositories through keyword search but miss the structural relationships, such as call graphs, inheritance hierarchies, and configuration dependencies, that define how software actually works. This makes agent navigation stochastic and difficult to reproduce across runs. We investigate whether lightweight static analysis can provide deterministic anchors for these agents: stable structural facts injected as plain-text comments that constrain probabilistic exploration and make navigation more predictable. Starting from a strong baseline, Codex from OpenAI, we systematically inject varying granularities of structural annotations and measure their effects on localization, trajectory behavior, and run-to-run stability. Our study identifies what we call the deterministic anchoring effect: static structure helps less by making agents "smarter" and more by making their navigation disciplined and reproducible. Three observations support this finding: (1) Anchoring works: lightweight call/inheritance topology improves function-level localization (+2.2pp Func@5) and shortens trajectories (-1.6 interaction rounds); (2) Anchoring is scale-sensitive: the optimal granularity and directionality depend on repository characteristics, where denser semantics show diminishing returns and hub-heavy projects benefit from inverse-only links that expose "who-calls-me" without forward edges; (3) Anchoring stabilizes: tags raise link-following rate from 0.15-0.18 to 0.21-0.24, roughly halve run-to-run variance, and improve single-run reliability (Pass@1 +3.4 pp) on medium-scale repositories, at the cost of roughly 10% more input tokens. These observations suggest practical guidelines: default to lightweight topology on medium projects, prune forward edges in large repositories, and reserve dense tags for implicit-dependency cases.

### [CE-8] arXiv:2605.06445 — Constraint Decay: The Fragility of LLM Agents in Backend Code Generation

Francesco Dente; Dario Satriani; Paolo Papotti. Published 2026-05-07. https://arxiv.org/abs/2605.06445

> Large Language Model (LLM) agents demonstrate strong performance in autonomous code generation under loose specifications. However, production-grade software requires strict adherence to structural constraints, such as architectural patterns, databases, and object-relational mappings. Existing benchmarks often overlook these non-functional requirements, rewarding functionally correct but structurally arbitrary solutions. We present a systematic study evaluating how well agents handle structural constraints in multi-file backend generation. By fixing a unified API contract across 80 greenfield generation tasks and 20 feature-implementation tasks spanning eight web frameworks, we isolate the effect of structural complexity using a dual evaluation with end-to-end behavioral tests and static verifiers. Our findings reveal a phenomenon of constraint decay: as structural requirements accumulate, agent performance exhibits a substantial decline. Evaluated configurations lose 27.28 points on average in assertion pass rates from baseline to fully specified tasks. Framework sensitivity analysis exposes performance disparities: mid-tier models succeed in minimal, explicit frameworks (e.g., Flask) but perform substantially worse on average in convention-heavy environments (e.g., FastAPI, Django). Finally, error analysis identifies data-layer defects (e.g., incorrect query composition and ORM runtime violations) as the leading root causes. This work highlights that jointly satisfying functional and structural requirements remains a key open challenge for coding agents.

### [CE-9] arXiv:2308.01861 — ClassEval: A Manually-Crafted Benchmark for Evaluating LLMs on Class-level Code Generation

Xueying Du; Mingwei Liu; Kaixin Wang; Hanlin Wang; Junwei Liu; Yixuan Chen; Jiayi Feng; Chaofeng Sha; Xin Peng; Yiling Lou. Published 2023-08-03. https://arxiv.org/abs/2308.01861

> In this work, we make the first attempt to evaluate LLMs in a more challenging code generation scenario, i.e. class-level code generation. We first manually construct the first class-level code generation benchmark ClassEval of 100 class-level Python code generation tasks with approximately 500 person-hours. Based on it, we then perform the first study of 11 state-of-the-art LLMs on class-level code generation. Based on our results, we have the following main findings. First, we find that all existing LLMs show much worse performance on class-level code generation compared to on standalone method-level code generation benchmarks like HumanEval; and the method-level coding ability cannot equivalently reflect the class-level coding ability among LLMs. Second, we find that GPT-4 and GPT-3.5 still exhibit dominate superior than other LLMs on class-level code generation, and the second-tier models includes Instruct-Starcoder, Instruct-Codegen, and Wizardcoder with very similar performance. Third, we find that generating the entire class all at once (i.e. holistic generation strategy) is the best generation strategy only for GPT-4 and GPT-3.5, while method-by-method generation (i.e. incremental and compositional) is better strategies for the other models with limited ability of understanding long instructions and utilizing the middle information. Lastly, we find the limited model ability of generating method-dependent code and discuss the frequent error types in generated classes. Our benchmark is available at https://github.com/FudanSELab/ClassEval.

### [CE-9] arXiv:2510.26130 — Beyond Synthetic Benchmarks: Evaluating LLM Performance on Real-World Class-Level Code Generation

Musfiqur Rahman; SayedHassan Khatoonabadi; Emad Shihab. Published 2025-10-30. https://arxiv.org/abs/2510.26130

> Large language models (LLMs) have advanced rapidly from well-studied function-level code generation to emerging repository-level approaches, yet this progression reveals a critical gap: class-level code generation, which is the fundamental building block connecting individual functions to complete repositories, remains systematically underexplored. Understanding class-level capabilities is a prerequisite to repository-level success, as current approaches cannot distinguish whether failures stem from basic implementation deficiencies or sophisticated context management issues. We introduce RealClassEval, a benchmark derived from real-world open-source repositories, comprising 400 classes divided into seen and unseen partitions based on model training cutoffs. Our systematic evaluation across seven state-of-the-art LLMs reveals fundamental limitations masked by synthetic benchmarks: while LLMs achieve 84 to 89% correctness on synthetic tasks, they attain only 25 to 34% on real-world classes, with minimal distinction between seen and unseen codebases. Notably, this performance range converges with concurrent work using rich natural language descriptions and repository context, suggesting that specification complexity cannot overcome core implementation bottlenecks. Documentation provides marginal improvements (1 to 3%), while retrieval augmentation yields greater gains (4 to7%), specifically with incomplete specifications. Error analysis reveals AttributeError, TypeError, and AssertionError dominate 84% of failures, with distinct patterns between synthetic (logic-focused) and real-world (object-oriented) scenarios. These findings establish the diagnostic foundation necessary for advancing both fundamental LLM capabilities and sophisticated repository-level approaches, while providing actionable guidance for production deployment strategies.

### [CE-10] arXiv:2501.04835 — Do Code LLMs Understand Design Patterns?

Zhenyu Pan; Xuefeng Song; Yunkun Wang; Rongyu Cao; Binhua Li; Yongbin Li; Han Liu. Published 2025-01-08. https://arxiv.org/abs/2501.04835

> Code Large Language Models (LLMs) demonstrate great versatility in adapting to various downstream tasks, including code generation and completion, as well as bug detection and fixing. However, Code LLMs often fail to capture existing coding standards, leading to the generation of code that conflicts with the required design patterns for a given project. As a result, developers must post-process to adapt the generated code to the project's design norms. In this work, we empirically investigate the biases of Code LLMs in software development. Through carefully designed experiments, we assess the models' understanding of design patterns across recognition, comprehension, and generation. Our findings reveal that biases in Code LLMs significantly affect the reliability of downstream tasks.

### [CE-21] arXiv:2609.17598 — Not All Agents Are Equal: Code Quality and Post-Merge Maintenance Across Five Autonomous Coding Agents in the Wild

Obada Kraishan. Published 2026-09-12. https://arxiv.org/abs/2609.17598

> Autonomous coding agents now open pull requests in public repositories at a scale that was out of reach two years ago, yet little is known about what happens to that code after it lands. This paper studies 37,623 provenance-labeled pull requests (PRs) from five commercial agents (OpenAI Codex, Devin, GitHub Copilot, Cursor, and Claude Code) and a matched human baseline, drawn from 2,807 GitHub repositories between December 2024 and July 2025. We combine the AIDev dataset with 58,792 cached GitHub API responses to measure security smells in added code, structural maintainability, post-merge churn, revert rates, and human review behavior. Three results stand out. First, quality differences are vendor-specific rather than uniform: Codex-authored PRs were reverted about half as often as human PRs (6.1% vs. 11.5%, odds ratio 0.50), while Devin PRs were reverted more often (14.5%, odds ratio 1.31). Second, agent code pooled across vendors was less likely than human code to contain a security smell (odds ratio 0.63), driven by fewer hardcoded credentials and eval-style constructs. Third, review effort concentrates unevenly: Copilot PRs drew the most human reviews and change requests, and Claude Code PRs waited the longest for a first human review (median 12.6 hours). All pipeline code, statistical reports, and figures are released for replication.

### [CE-22] arXiv:2603.27130 — A Large-Scale Comprehensive Measurement of AI-Generated Code in Real-World Repositories

Tianhao Mao; Dongfang Zhao; Haixu Tang; Xiaofeng Wang; Hang Zhang. Published 2026-03-28. https://arxiv.org/abs/2603.27130

> Large language models (LLMs) are rapidly transforming software engineering by enabling developers to generate code ranging from small snippets to entire projects. As AI-assisted code becomes increasingly integrated into real-world systems, understanding its characteristics and impact is critical. Existing study on AI-generated code is usually limited in the lab setting with synthetic benchmarks and small-scale coding tasks and covers limited metrics. AI-assisted code's manifestation in real-world codebases and its differences between human-written one remain unclear. To close this gap, we perform a first large-scale measurement study of AI-assisted code, in comparison with the human-written, in real-world repositories. We study a comprehensive set of metrics including both code-level aspects (e.g., structural and graph-level complexity, coding style, security quality, etc.) and commit-level characteristics (e.g., commit size, frequency, post-commit stability, etc.). Our results provide new findings and insights: some contrast previous observations in the lab setting (e.g., we conclude that real-world AI-Human differences on code-level metrics are rather small instead of more pronounced), some extend prior results with finer-grained observations (e.g., the variance of security quality across different programming languages), yet more are presented for the first time on aspects not covered before (e.g., code duplication rate, commit size and stability, etc.). Based on these comprehensive real-world results, we also discuss the practical implications of AI-assisted programming.

### [CE-23] arXiv:2503.07832 — RefactorBench: Evaluating Stateful Reasoning in Language Agents Through Code

Dhruv Gautam; Spandan Garg; Jinu Jang; Neel Sundaresan; Roshanak Zilouchian Moghaddam. Published 2025-03-10. https://arxiv.org/abs/2503.07832

> Recent advances in language model (LM) agents and function calling have enabled autonomous, feedback-driven systems to solve problems across various digital domains. To better understand the unique limitations of LM agents, we introduce RefactorBench, a benchmark consisting of 100 large handcrafted multi-file refactoring tasks in popular open-source repositories. Solving tasks within RefactorBench requires thorough exploration of dependencies across multiple files and strong adherence to relevant instructions. Every task is defined by 3 natural language instructions of varying specificity and is mutually exclusive, allowing for the creation of longer combined tasks on the same repository. Baselines on RefactorBench reveal that current LM agents struggle with simple compositional tasks, solving only 22% of tasks with base instructions, in contrast to a human developer with short time constraints solving 87%. Through trajectory analysis, we identify various unique failure modes of LM agents, and further explore the failure mode of tracking past actions. By adapting a baseline agent to condition on representations of state, we achieve a 43.9% improvement in solving RefactorBench tasks. We further extend our state-aware approach to encompass entire digital environments and outline potential directions for future research. RefactorBench aims to support the study of LM agents by providing a set of real-world, multi-hop tasks within the realm of code.

### [CE-24] arXiv:2602.03712 — SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring

Yisen Xu; Jinqiu Yang;  Tse-Hsun;  Chen. Published 2026-02-03. https://arxiv.org/abs/2602.03712

> Large Language Models (LLMs) have recently attracted wide interest for tackling software engineering tasks. In contrast to code generation, refactoring demands precise, semantics-preserving edits that improve program structure, which also makes automated evaluation challenging. However, existing refactoring benchmarks commonly suffer from three shortcomings: limited coverage of refactoring scenarios, the inclusion of instances that mix refactoring with unrelated changes, and insufficient repository-level context for realistic assessment. To mitigate these issues, we introduce SWE-Refactor, a new benchmark for LLM-based code refactoring. SWE-Refactor comprises 1,099 developer-written, behavior-preserving refactorings mined from 18 Java projects, including 922 atomic and 177 compound instances. Each instance is validated via compilation, test execution, and automated refactoring detection tools to ensure correctness. We evaluate nine widely used LLMs on SWE-Refactor, covering models such as GPT-4o-mini, DeepSeek-V3, and CodeLLaMa, to provide representative reference results. Our results show that complex and compound refactorings remain the primary source of failures; notably, an OpenAI Codex agent achieves only 39.4% success on compound instances. We release SWE-Refactor and all evaluation results to facilitate future research on LLM-based code refactoring.
