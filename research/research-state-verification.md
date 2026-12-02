# State verification in review: LLM-written models, checkers and judges

Date: 2026-12-01. Keys: `[SV-n]`. Purpose: the evidence behind arbiter's state gate (ledger T-38 to T-41, A-20,
X-18 to X-20) and its judge.

## 1. Scope and reading depth

- arXiv items `[SV-1]`…`[SV-10]`: abstract read (re-fetched from the arXiv API on 2026-12-01 and quoted in §4); full
  text not read.
- Tool pages `[SV-22]`…`[SV-25]`: README and skill files read as listed in §4; GitHub metadata as of 2026-12-01.
- `[SV-20]` is a second-hand summary; `[SV-21]` is the X thread itself. `[SV-26]` is a publisher snippet.
- everystate's behaviour was observed only where part B's tests ran it (see §5).

## 2. Findings

**LLM-written TLA+ is unreliable.** Over 30 models and 205 specifications, LLMs reach "up to 26.6% syntactic
correctness but only 8.6% semantic correctness" `[SV-2]`. On 111 TLA+-Bench tasks Claude Opus 4.8 scores 28%, and
renaming identifiers lowers it to 18%, mostly because of how the benchmark grades `[SV-3]`.

**The contract matters, not the language.** A controlled comparison on SysMoBench separates language, specification
contract and prompt: "the specification contract, not the language, governs fidelity", and "conformance against the
real system is the only phase that discriminates among models" `[SV-4]`. SysMoBench grades a generated model with
four automated metrics: syntax, runtime, conformance to system code, and invariant correctness `[SV-1]`.

**Agents find real bugs when a checker and a replay close the loop.** Specula's agents wrote TLA+ for 48 open-source
system projects and found 249 bugs `[SV-5]`. Agentic model checking follows "agents propose, solvers verify" `[SV-6]`;
COBALT-TLA feeds the checker's traces back to the model `[SV-7]`. An LLM infers state machines from protocol source at
over 90% precision `[SV-8]`.

**Model and code drift apart.** At MongoDB, trace-checking the server against an abstract specification was
impractical; generating test cases from the model worked `[SV-9]`. A decade of industrial TLA+ use is surveyed in
`[SV-10]`.

**The playbook's origin.** "Find the implicit state machines, build a TLA model" reached arbiter through a pasted
summary of Tobi Lütke on the Founders podcast `[SV-20]`; the prompt is credited to Steve Ruiz (2026-10-31), and one
user reports "10+ bugs" from a skill built on it `[SV-21]`. "A thousand bugs" and the 10–100x merge numbers have no
data behind them.

**Existing skills write specs; none judges one.** tlaplus/AgentSkills generates models from C, C++ and Rust source and
has no judging skill `[SV-22]`; everystate's skill gives modelling and reporting rules, including "see it fail"
`[SV-23]`; Specula and the other tools in `[SV-25]` target system code. Two Rust checkers exist: everystate, which
reads TLC `.cfg` files, uses TLC's exit codes and prints one JSON object `[SV-23]`, and tla-rs (`tla-checker`) with a
supported subset and bounded `Nat` `[SV-24]`.

## 3. Design that follows

1. The model fills a strict JSON machine contract; arbiter renders the TLA+ itself, because the contract governs
   fidelity and free-form TLA+ is rarely semantically right `[SV-4]` `[SV-2]`.
2. arbiter enumerates every reachable state in Python and the Rust checker everystate must agree on the rendered
   module (no JVM) `[SV-23]`.
3. A judge agent (SJ) checks each model against the code before its violations count, with SysMoBench's metrics as the
   rubric and one repair round `[SV-1]` `[SV-23]`.
4. A violation is only a candidate: the verifiers and the proof agent replay the call sequence as a test before it can
   block ("agents propose, solvers verify") `[SV-6]` `[SV-9]`.
5. Tests are traced to show that every changed branch and model action runs, the code-side check that trace
   conformance could not give at MongoDB `[SV-9]`.

## 4. Verbatim sources

# Verbatim source material captured 2026-12-01 (non-arXiv; arXiv abstracts are re-fetched by the plan's script)

Copy each block unchanged into `research/research-state-verification.md` §"Verbatim sources". Do not paraphrase inside quotes.

## SV-20. The owner's pasted summary of Tobi Lütke on the Founders podcast (Vietnamese, as pasted 2026-12-01)

> 🚨 CEO Shopify vừa nói thẳng: gần như toàn bộ engineering ở Shopify giờ chạy bằng "nhà máy agent", và ai chưa hiểu chữ này thì đang tụt lại một khoảng cách không đo nổi 🥶
>
> Tobi Lütke, người tự tay viết những dòng code đầu tiên của Shopify hơn 20 năm trước, lên podcast Founders của David Senra tuần này. Không nói lý thuyết. Nói đúng việc ông ấy vừa làm.
>
> Nguyên văn: "Almost all engineering at Shopify now happens through factories. Constellations of AI agents, each with a different job."
>
> Và: "Tôi quyết định vào thứ Sáu, thứ Hai đã có production code. Tôi viết lại hệ thống host toàn bộ code của Shopify trong một cuối tuần, hết 2.000 đô token."
>
> Hệ thống đó là Beta, chỗ hàng nghìn engineer Shopify đẩy code vào mỗi ngày. Trước đây là một team chuyên trách giữ cả năm. Giờ là một cuối tuần và 2.000 đô.
>
> Con số đi kèm: PR merge ở Shopify đang nhanh gấp 10 tới 100 lần mức cao nhất trong lịch sử công ty. Không phải nhanh hơn chút. Nhanh hơn hai chữ số.
>
> Nhưng chỗ làm mình nghĩ lâu nhất không phải tốc độ. Là chữ verification.
>
> Lütke nói formal verification là thứ ông từng biết chỉ tồn tại trong academia, và giờ nó là phần quan trọng nhất của nghề. Lý do rất đơn giản: code review vốn đã là một bản formal verification do người làm, bản kém hơn. Còn agent tạo code nhiều hơn số code con người có thể review nổi. Nên cái eo cổ chai của ngành đã chuyển từ "viết được không" sang "chứng minh được là đúng không".
>
> Playbook 4 bước ông ấy đưa ra, áp lên bất kỳ codebase nào:
> 1. Bảo AI tìm hết implicit state machine và làm chúng tường minh. Ông nói sẽ lòi ra cả nghìn bug.
> 2. Sinh model TLA cho toàn bộ state có thể tới được.
> 3. Quét bảo mật.
> 4. Rebuild bằng ngôn ngữ an toàn hơn như Rust, dựa trên formal verification và acceptance test.
>
> Một câu nữa mình thấy đúng kinh khủng: "agents love rules but not abstractions". Rails và cả đống abstraction sinh ra vì ngành thiếu người trầm trọng, phải mua năng suất bằng mọi giá. Giờ không thiếu nữa, nên lớp abstraction đó thành nợ.
>
> Và lý do phần lớn người dùng AI kém, theo Lütke, là "insufficiently ambitious prompting": mình dặn AI cách giải trước khi để nó chất vấn xem bài toán có đáng giải không. Ông ấy ngồi kéo nguyên prompt history của engineer ra, gom lại, chỉ cho họ thấy chỗ nào giả định của họ đang bóp nghẹt kết quả.
>
> Phần mình muốn anh em đọc kỹ hơn là cú twist. Cái walgit ông ấy viết trong cuối tuần đó, engineer Kelly Sommers soi code và tìm ra bug distributed systems cổ điển ở phần conditional delete trên S3. Test pass vì memstore trong bộ test xử lý khác S3 thật.
>
> Đúng y cái ông ấy nói trên podcast. Ship được trong một cuối tuần. Nhưng một cuối tuần không mua được sự đúng đắn. Cái đắt nằm ở chỗ verify, và đó là chỗ hầu hết team Việt mình vẫn đang bỏ trống.
>
> Mình nghĩ câu hỏi thật cho anh em không phải "có nên dùng agent không". Mà là: nếu mai code do agent viết gấp 50 lần hôm nay, team bạn có ai đang giữ vai trò người chứng minh nó đúng, hay vẫn đang thuê người review từng PR bằng mắt? 💀

Status: second-hand summary, author unknown; the podcast itself was not listened to. Episode: David Senra, "Jensen Huang, AI & Why Founders Are Irreplaceable | Tobi Lütke, Shopify", published 2026-11-22, 1h 9m 41s (listing: https://finance.biggo.com/podcast/3917cdf37804f3cb; video https://youtu.be/w0oOxs0WKNk).

## SV-21. X thread, https://x.com/tobi/status/2125277893223940424 (read 2026-12-01)

- tobi lutke (@tobi), 2026-11-24 17:18: "My words can heal your codebase", quoting Anton Zolotov (@azolotov), 2026-11-24: "Heard @tobi suggest asking AI to identify implicit state machines in a codebase, map the states and transitions and build a TLA model to find bug. I asked AI to grab the podcast episode and turn what he said into a skill. Found 10+ bugs."
- David K (@DavidKPiano), 2026-11-29: "Just to give credit where it's due (many people misattributing), this is originally from Steve:" quoting Steve Ruiz (@steveruizok, tldraw), 2026-10-31: "good prompt "find all of the implicit state machines in my app""
- Charlie Revett (@8thpark), 2026-11-24: "> Find implicit state machines in this codebase. Map their states and transitions, and flag any invalid states, races, or lost updates. /skill ↑"

## SV-22. tlaplus/AgentSkills, `skills/tlaplus-from-source/SKILL.md` (MIT, 49 stars, last push 2026-02-04; repo holds three skills: tlaplus-from-source, tlaplus-add-variable, tlaplus-split-action; none judges a spec)

Front matter description: "Generate a high-level TLA+ model from source code (C, C++, Rust, etc.). Analyzes code to understand its purpose, creates abstractions, writes TLA+ specification, and proposes invariants and properties. Use when the user wants to model source code in TLA+, create a formal specification from implementation, or verify concurrent/distributed algorithms."

"## Philosophy

TLA+ models should capture **what** the system does, not **how** it does it:
- Focus on state transitions and their effects
- Abstract away implementation details (memory management, error handling boilerplate)
- Identify the core concurrent/distributed behavior worth verifying
- Keep the model small enough to be tractable for model checking"

Step 1.3: "List all mutable state that affects the system's behavior: ... **Look for:** - Atomic variables (concurrent state) - Protected fields (mutex-guarded data) - State enums (state machines) - Reference counts - Queues and buffers"

Step 1.4 table row: "| State machine | Enum state, switch statements | `pc` variable with transitions |"

Step 2.3: "**Exclude:** - Error handling paths (unless modeling failure modes) - Logging and diagnostics - Performance optimizations that don't affect correctness - Memory management details"

URL: https://raw.githubusercontent.com/tlaplus/AgentSkills/main/skills/tlaplus-from-source/SKILL.md

## SV-23. mattzcarey/everystate (Rust, MIT, 944 stars, created 2026-11-12, crates.io and npm v0.4.5 on 2026-11-30)

README: "A lightning-fast TLA+ model checker. It reads `.tla` specs and TLC `.cfg` files, checks every reachable state, and reports results in TLC's format. No Java needed."

README: "Trace conformance (`everystate conform`): check a log of the real system against the spec."

README: "Exit status is 12, as with TLC."

README, "For scripts and agents": `everystate -json examples/Counter.tla` prints
`{"status":"invariant","name":"NeverFour","generated":5,"distinct":5,"queue":0,"depth":5,
 "trace":[{"action":null,"state":{"n":"0"}},{"action":"Next","state":{"n":"1"}}, ...]}`

Install: `npm install -g everystate`, `brew install mattzcarey/tap/everystate`, `cargo install everystate`.

`skills/formal-verification/SKILL.md`:

"A test checks the cases someone thought to write. A model checker checks every order of steps in a small model of the design."

"It verifies the model, not the code. It does not answer "is this function correct for every input"; use property-based tests or a verifier that runs on the code for that. To check that the running code behaves like the model, record a run and use `everystate conform`"

Exit table: "| 0 | every reachable state checked, nothing found | | 10 | an `ASSUME` is false | | 11 | deadlock: a state with no next step | | 12 | an invariant is violated | | 13 | a liveness property is violated | | 150 / 151 | the spec / the `.cfg` does not parse |"

"The JSON object has `status` (`ok`, `invariant`, `liveness`, `deadlock`, ...), the state counts, and on a failure `name` and `trace`: the shortest list of `{action, state}` steps that reaches it."

"`npx everystate -json Spec.tla                 # one JSON object on the last line of stdout`"

"2. **Model the steps, not the code.** One variable per piece of state that matters, one action per step that can interleave with others. What the model treats as one step must be one indivisible step in the code: a read followed by a write is two actions unless a lock or transaction makes it one."

"5. **Run it and read the result.** On a violation, retell the trace as a short story in the code's words. Then decide: is this a real bug, or did the model allow a step the code cannot take? Check against the code before changing either."

"6. **See it fail.** A check that has never failed proves nothing. Break the model the way the code could be broken (remove the guard, reorder two steps) and confirm the checker reports it."

"7. **Report honestly.** Say what was checked, at which bounds, under which assumptions, and what the model leaves out. A pass covers the model at those bounds, not the whole system."

"Do not weaken a property or the model to get a pass, and do not change product code unless asked: a counterexample on the current code is a finding to report."

URLs: https://github.com/mattzcarey/everystate , https://raw.githubusercontent.com/mattzcarey/everystate/main/skills/formal-verification/SKILL.md

## SV-24. fabracht/tla-rs (Rust, MIT OR Apache-2.0, 84 stars, created 2026-02-04, crate `tla-checker` v0.24.11 on 2026-10-28)

README: "A TLA+ model checker and interactive exploration tool written in Rust." ... "It's a lightweight alternative to the official TLC model checker for specs that fit its supported subset."

Install: `cargo install tla-checker` (binaries `tla`, `tla-mcp`). Options include `--config PATH`, `--json`, `--trace-json FILE`, `--validate`, `--allow-deadlock`.

TLA_SUPPORT.md: "By default `Nat` is bounded to `0..100` and `Int` to `-100..100`, so `1000 \in Nat` is FALSE with no warning"

URL: https://github.com/fabracht/tla-rs

## SV-25. Other tools seen, not adopted (GitHub metadata read 2026-12-01)

| Repo | Stars | Licence | What |
|---|---|---|---|
| specula-org/Specula | 730 | Apache-2.0 | "An agentic tool for finding deep bugs in system code using TLA+"; README: "Specula finds deep bugs in concurrent and distributed system code. It uses coding agents to write TLA+ specs of the target system, including invariants that capture the system's correctness properti…" |
| aidenybai/tla-ts | 299 | MIT | "Formally verify TypeScript code with TLA+" (TypeScript interpreter and checker) |
| younes-io/agent-skills | 21 | MIT | "agentic skills to write TLA+ specs or TLAPS proofs" |
| tlaplus-x/tlx | 10 | MIT | "Native-code model checking for TLA+, written in Rust." |
| zoratu/tlaplusplus | 5 | GPL-3.0 | "TLA+ model checker written in Rust." |
| DylanCkawalec/Leslie | 5 | Apache-2.0 | TLA+ agent skill tree |
| paralin/tla-skill | 3 | MIT | "Agent skill: model your whole program in TLA+ beside the code, checked by tla-ts, and simplify spec and code together." |
| brianwu02/tla-claude-code | 2 | MIT | "Claude Code skill that wraps TLA+ formal verification to find concurrency bugs, race conditions, and UX flow issues." |

## SV-26. Wedyan and Abufakher, IET Software 2020, abstract (as shown in the publisher's search snippet)

"The impact of design patterns on quality attributes has been extensively evaluated in studies with different perspectives, objectives, metrics, and quality attributes, leading to contradictive and hard to compare results."

URL: https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/iet-sen.2018.5446

## 4b. arXiv abstracts (fetched 2026-12-01)

### [SV-1] arXiv:2509.23130 — SysMoBench: Evaluating AI on Formally Modeling Complex Real-World Systems

Qian Cheng; Ruize Tang; Emilie Ma; Finn Hackett; Peiyang He; Yiming Su; Ivan Beschastnikh; Yu Huang; Xiaoxing Ma; Tianyin Xu. Published 2025-09-27. https://arxiv.org/abs/2509.23130

> Formal models are essential to specifying large, complex computer systems and verifying their correctness, but are notoriously expensive to write and maintain. Recent advances in generative AI show promise in generating certain forms of specifications. However, existing work mostly targets small code, not complete systems. It is unclear whether AI can deal with realistic system artifacts, as this requires abstracting their complex behavioral properties into formal models. We present SysMoBench, a benchmark that evaluates AI's ability to formally model large, complex systems. We focus on concurrent and distributed systems, which are keystones of today's critical computing infrastructures, encompassing operating systems and cloud infrastructure. We use TLA+, the de facto specification language for concurrent and distributed systems, though the benchmark can be extended to other specification languages. We address the primary challenge of evaluating AI-generated models by automating metrics like syntactic and runtime correctness, conformance to system code, and invariant correctness. SysMoBench currently includes eleven diverse system artifacts: the Raft implementation of Etcd and Redis, the leader election of ZooKeeper, the Spinlock, Mutex, and Ringbuffer in Asterinas OS, etc., with more being added. SysMoBench enables us to understand the capabilities and limitations of today's LLMs and agents, putting tools in this area on a firm footing and opening up promising new research directions.

### [SV-2] arXiv:2606.05792 — Can LLMs Write Correct TLA+ Specifications? Evaluating Natural-Language-to-TLA+ Generation

Arslan Bisharat; Brian Ortiz; Eric Spencer; Khushboo Bhadauria; TaiNing Wang; George K. Thiruvathukal; Konstantin Laufer; Mohammed Abuhamad. Published 2026-06-04. https://arxiv.org/abs/2606.05792

> TLA+ has supported industrial verification at companies such as Amazon and Microsoft, yet writing correct TLA+ specifications from natural language still requires time and expertise, which limits adoption. LLMs show promise, but no prior study measures whether they produce semantically correct TLA+ specifications from natural language. This paper presents the first systematic evaluation of LLM-based TLA+ specification synthesis from natural language. Our study evaluates 30 LLMs across eight families on a curated dataset of 205 TLA+ specifications: 25 open-weight models across four prompting strategies (2,600 runs) and 5 proprietary models under few-shot prompting (130 runs), all validated by the SANY parser and TLC model checker. LLMs achieve up to 26.6% syntactic correctness but only 8.6% semantic correctness, with successes exclusive to progressive prompting. Results show that model size does not predict quality, e.g., DeepSeek r1:8b outperforms its 70B variant across all strategies, which suggests the importance of reasoning alignment for formal languages. Code-specialized models consistently underperform due to negative transfer from mainstream language training. We identify five recurring hallucination categories, all traceable to specific training data biases. These results suggest that current LLMs do not generate reliable TLA+ specifications without expert oversight. We release the evaluation framework, code, and dataset to support reproducibility and future research.

### [SV-3] arXiv:2610.29767 — ALIAS: Evaluating Performance and Memorization in LLM-Written TLA+ Specifications

Arslan Bisharat; Mujtaba Nazari; Khushboo Bhadauria; Brian Ortiz; Eric Spencer; Beatriz Santos; TaiNing Wang; George K. Thiruvathukal; Konstantin Laufer; Mohammed Abuhamad. Published 2026-10-21. https://arxiv.org/abs/2610.29767

> Memorization inflates the benchmark scores of large language models (LLMs), since a model can reproduce answers it saw in training. Researchers test for it with consistent identifier renaming (CIR), which gives every identifier in a task a new name, and treat a lower score on the renamed task as evidence of recall. We test this method on the Temporal Logic of Actions Plus (TLA+) language, whose model checker acts as an oracle by confirming whether a renamed task preserves the exact behaviors of the original. Across 111 TLA+-Bench tasks, renaming lowers the correctness of Claude Opus 4.8 from 28% to 18% and of GPT-5 from 9% to 7%. Most of this decrease comes from how the test grades, which requires exact names that most descriptions never state. Grading by behavior shrinks the decrease to about 3 percentage points for Opus 4.8 and to 0 for GPT-5. In two model families fine-tuned on disjoint halves of the tasks, renaming removes about half of the training gain in likelihood and costs 4.9 percentage points (Qwen) and 1.3 percentage points (Gemma) on unseen tasks. A lower score after renaming therefore mixes memorization, name-based grading, and the cost of new names.

### [SV-4] arXiv:2607.13092 — Executable JavaScript as a Checkable Specification Language: A JS-SAM Case Study on SysMoBench

Jean-Jacques Dubray. Published 2026-07-14. https://arxiv.org/abs/2607.13092

> Can large language models write faithful formal specifications of real systems, and does it matter whether they write in a formal language they have seen rarely or in a mainstream language abundant in their training data? We study this on SysMoBench, which grades a generated specification in four phases, the decisive one replaying execution traces captured from the running system. We add JS-SAM, its first non-formal backend, in which a specification is executable JavaScript written in the SAM pattern, a pattern whose semantics mirror TLA+, and run a controlled comparison that separates three variables an ordinary head-to-head entangles: the language, the specification contract (the shape the model must fill), and the prompt. The study spans four frontier models and three systems (an operating-system spinlock, a distributed lock service, and the Etcd Raft consensus implementation), with counterexample-driven repair. Three findings emerge. First, conformance against the real system is the only phase that discriminates among models; internal consistency is inexpensive to satisfy, and a specification that looks right is not thereby right. Second, once the comparison is drawn like for like, the specification contract, not the language, governs fidelity: JavaScript in the shape of the TLA+ transition relation is as faithful as TLA+. Third, a minimal contract carries transcription but not semantic derivation: at consensus scale the difficulty becomes understanding the protocol, which no contract shape and no language supplies. We frame executable JavaScript as a checkable specification substrate that complements, rather than replaces, the verification TLA+ provides, and present the study as a case study.

### [SV-5] arXiv:2607.25333 — Specula: Scaling formal specifications for autonomous model checking of system code

Qian Cheng; Saad Mohammad Rafid Pial; Ruize Tang; Yiming Su; Emilie Ma; Finn Hackett; Ivan Beschastnikh; Yu Huang; Tianyin Xu. Published 2026-07-28. https://arxiv.org/abs/2607.25333

> Specula is a push-button agentic system that generates high-quality formal specifications for large, complex system code and uses the specifications for highly effective model checking and bug finding. Specula employs large language model (LLM) based coding agents to autonomously develop TLA+ specifications, including invariants that describe correctness properties of the target system and formal models that describe the system implementation with the right level of abstractions. Specula is fully autonomous and thus eliminates the barrier of applying formal methods to real-world system code (as in traditional human-centric approaches). Meanwhile, Specula addresses limitations of LLM-driven techniques like reward hacking and hallucinations through self-evolving loops that iteratively improve specification quality by enabling the agents to deepen their understanding of system code and its behaviors. We have used Specula to check 48 open-source system projects; Specula found 249 bugs including many deep bugs that are hard to find by existing approaches. Specula has been used by several companies and is maintained at https://github.com/specula-org/Specula.

### [SV-6] arXiv:2605.21434 — Agentic Model Checking

Youcheng Sun; Jiawen Liu; Humaid Alqasimi; Lucas Cordeiro; Daniel Kroening; Chun Jason Xue. Published 2026-05-20. https://arxiv.org/abs/2605.21434

> Verifying large software systems is difficult. Formal specifications are rarely available, and the assumptions that code relies on are often encoded implicitly at call sites rather than enforced at function boundaries. This paper presents agentic model checking, a verification scheme that combines LLM agents with bounded model checking (BMC) under the principle that agents propose, solvers verify: agents perform semantic reasoning such as specification inference and verification planning, while the formal backend checks the resulting bounded verification queries. We realize this scheme in BMC-Agent, an agentic verification system built on an off-the-shelf bounded model checker. The key contribution of this paper is agentic orchestration of the model checker. Rather than fixing a single verification recipe, BMC-Agent plans how bounded model checking should be applied to each verification task. It infers function specifications, configures the verification task, decomposes the analysis using specification-constrained stubs, validates counterexamples through deterministic checks and replay, and iteratively refines specifications in response to spurious witnesses. This orchestration enables the same BMC engine to scale from individual functions to large software systems, preserving solver-backed verification. We evaluate BMC-Agent on LLM-generated operating-system and compiler code, standard verification benchmarks, and mature OSS-Fuzz-hardened libraries. Across these workloads, BMC-Agent discovers confirmed defects in heavily tested software and produces bounded verification results without requiring manually written specifications. These results demonstrate that agentic orchestration substantially extends the practical scalability of bounded model checking for real-world software.

### [SV-7] arXiv:2604.12172 — COBALT-TLA: A Neuro-Symbolic Verification Loop for Cross-Chain Bridge Vulnerability Discovery

Dominik Blain. Published 2026-04-14. https://arxiv.org/abs/2604.12172

> We present COBALT-TLA, a neuro-symbolic verification loop that pairs an LLM with TLC, the TLA+ model checker, in an automated REPL. The LLM generates bounded TLA+ specifications; TLC acts as a semantic oracle; structured error traces are parsed and injected back into the model's context to drive convergence. We evaluate the system against three cross-chain bridge targets, including a faithful model of the Nomad $190M exploit. COBALT-TLA reaches a verified BUG_FOUND state in at most 2 iterations on all targets, with TLC execution consistently below 0.30 seconds. Notably, the system autonomously discovers an unprompted vulnerability class -- the Optimistic Relay Attack -- not present in the human-written baseline specification. We argue that deterministic prover feedback is sufficient to neutralize LLM hallucination in formal methods, transforming zero-shot code generation into a convergent proof-finding strategy.

### [SV-8] arXiv:2405.00393 — Unleashing the Power of LLM to Infer State Machine from the Protocol Implementation

Haiyang Wei; Ligeng Chen; Zhengjie Du; Yuhan Wu; Haohui Huang; Yue Liu; Guang Cheng; Fengyuan Xu; Linzhang Wang; Bing Mao. Published 2024-05-01. https://arxiv.org/abs/2405.00393

> State machines are essential for enhancing protocol analysis to identify vulnerabilities. However, inferring state machines from network protocol implementations is challenging due to complex code syntax and semantics. Traditional dynamic analysis methods often miss critical state transitions due to limited coverage, while static analysis faces path explosion issues. To overcome these challenges, we introduce a novel state machine inference approach utilizing Large Language Models (LLMs), named ProtocolGPT. This method employs retrieval augmented generation technology to enhance a pre-trained model with specific knowledge from protocol implementations. Through effective prompt engineering, we accurately identify and infer state machines. To the best of our knowledge, our approach represents the first state machine inference that leverages the source code of protocol implementations. Our evaluation of six protocol implementations shows that our method achieves a precision of over 90%, outperforming the baselines by more than 30%. Furthermore, integrating our approach with protocol fuzzing improves coverage by more than 20% and uncovers two 0-day vulnerabilities compared to baseline methods.

### [SV-9] arXiv:2006.00915 — eXtreme Modelling in Practice

A. Jesse Jiryu Davis; Max Hirschhorn; Judah Schvimer. Published 2020-05-28. https://arxiv.org/abs/2006.00915

> Formal modelling is a powerful tool for developing complex systems. At MongoDB, we use TLA+ to model and verify multiple aspects of several systems. Ensuring conformance between a specification and its implementation can add value to any specification; it can avoid transcription errors, prevent bugs as a large organization rapidly develops the specified code, and even keep multiple implementations of the same specification in sync. In this paper, we explore model-based testing as a tool for ensuring specification-implementation conformance. We attempted two case studies: model-based trace-checking (MBTC) in the MongoDB Server's replication protocol and model-based test-case generation (MBTCG) in MongoDB Realm Sync's operational transformation algorithm. We found MBTC to be impractical for testing that the Server conformed to a highly abstract specification. MBTCG was highly successful for Realm Sync, however. We analyze why one technique succeeded and the other failed, and advise future implementers making similar attempts at model-based testing.

### [SV-10] arXiv:2411.13722 — A Systematic Literature Review on a Decade of Industrial TLA+ Practice

Roman Bögli; Leandro Lerena; Christos Tsigkanos; Timo Kehrer. Published 2024-11-20. https://arxiv.org/abs/2411.13722

> TLA+ is a formal specification language used for designing, modeling, documenting, and verifying systems through model checking. Despite significant interest from the research community, knowledge about usage of the TLA+ ecosystem in practice remains scarce. Industry reports suggest that software engineers could benefit from insights, innovations, and solutions to the practical challenges of TLA+. This paper explores this development by conducting a systematic literature review of TLA+'s industrial usage over the past decade. We analyze the trend in industrial application, characterize its use, examine whether its promised benefits resonate with practitioners, and identify challenges that may hinder further adoption.

## 5. Not verified

- The podcast audio `[SV-20]`: only a second-hand summary was read.
- Kelly Sommers' review of the weekend project `[SV-20]`: not located.
- Any paper's full text: abstracts only.
- everystate beyond what `tests/test_statecheck.py` ran: the rendered subset (finite string domains, guards as set
  membership, `UNCHANGED`, `[][Next]_vars`, `INVARIANT`, `CHECK_DEADLOCK FALSE`), `-json` output with `status`
  `ok`, `invariant` and `invariant-init` (the last is not in its README), `name` and `distinct`.
