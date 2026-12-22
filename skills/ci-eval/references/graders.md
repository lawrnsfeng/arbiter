# Graders

Source keys `[Rn]` resolve in `research/research-ci-evals.md` §5. Evidence tags as in `suite.md`: `[Observed: <project>]`, `[Guidance: Rn]`, `[Design choice]`.

## 1. The grader ladder

Use the first rung that can decide the property. Mix rungs within one case: cheap checks first, the judge only on what passes them.

| Rung | Grader | Use for | Cost of being wrong | Evidence |
|---|---|---|---|---|
| G1 | **End state / execution**: tests pass, the diff applies, the file, row or value exists, nothing off-limits touched | anything an agent does to an environment `[R4]` | low: reproducible | [Observed: Aider unit tests] |
| G2 | **Deterministic check**: schema, exact or normalised match, regex, required and forbidden strings, a numeric tolerance, a location match (same file, within N lines, expected category) | facts, formats, presence and absence | brittle: rejects valid paraphrase, so normalise `[R4]` | [Observed: goose, OpenHands] |
| G3 | **Model judge** with a rubric, pinned model, structured output | tone, grounding, "invents nothing beyond the policy", quality of an explanation | drifts and is biased: calibrate (§3) | [Guidance: R3] |
| G4 | **Human review** | calibrating G3, auditing failures, release sign-off | slow and expensive: "avoid if possible" in the loop `[R3]` | [Guidance: R3] |

"Code-based grading: Fastest and most reliable … LLM-based grading: … Test to ensure reliability first, then scale" `[R3]`. Deterministic where possible, judges where necessary, humans for validation `[R2]`. [Guidance: R2]

## 2. Rules for every grader

- **Unit-test the harness, graders and metrics with a fake or scripted model**, no network. [Observed: Inspect `mockllm`, goose cassettes, OpenHands mock server, Aider mocks]
- **Gold solver and null run before the first paid pass.** A solver that returns the reference answers must score near 100%; an empty or constant answer must score near 0. Two short runs catch most wiring bugs `[R4]`. [Observed: Inspect "Include a simple gold solver to validate plumbing and scoring logic"]
- **A change to a scorer is proven both ways**: its new tests fail when the change is reverted. [Observed: Inspect `EVALUATION_CHECKLIST.md`]
- **Grade the outcome, not the path.** Requiring an exact tool-call sequence or wording fails valid solutions `[R2][R4]`. Check trajectories only for properties that matter on their own: a forbidden tool, a step budget. [Guidance: R2]
- **One property per check.** `{correct, grounded, format}` as separate results, not one blended score; one judge call per property `[R2][R4]`. [Guidance: R2]
- **No answer is not a negative answer.** Empty, crashed, truncated or unparseable output is `status: error` or `truncated`, never the same label as "found nothing" `[R4]`. This matters most where "none" is a valid answer (detectors, reviewers, classifiers). [Guidance: R4]
- **Infra failures are unscored, never a zero for the model.** A timeout, a rate-limit error after retries, a grader crash goes to the error stream, never into the pass rate `[R4]`; retry only the grader, holding the model's output fixed. `templates/gate.py` refuses a verdict above the error-rate limit. [Observed: Inspect Score.unscored()]
- **Refusals are their own outcome**, counted separately from capability failures `[R4]`. [Guidance: R4]
- **Write a wrong-but-plausible answer and confirm it fails** (lenient grader); paraphrase a right answer and confirm it passes (rigid grader) `[R4]`. [Guidance: R4]
- **Cheat resistance**: a grader the SUT can satisfy without doing the task (hard-coded output, an empty string a lenient regex accepts, instructions injected into the judge's input) will be found under optimisation pressure `[R4]`. [Guidance: R4]
- **Aggregation fits the risk**: mean for typical quality; fail-on-any for rare high-stakes behaviour (`critical` cases) `[R4]`. [Guidance: R4]
- **Assert the served model.** Read the model id from each response and fail the attempt when it is not the one configured: a silent fallback measures something else `[R4]`. [Guidance: R4]

## 3. Model judges

- **Pin the judge model and its prompt** in the repo; a change to the default judge is a version bump (`suite.md` §5), followed by a baseline re-run: scores across a judge change are not comparable `[R4]`. [Observed: Inspect `EVALUATION_CHECKLIST.md`]
- **Not the SUT's own model.** "Generally best practice to evaluate with a different model from the one used to generate the evaluated output" `[R3]`; self-preference is a known bias `[R4]`. [Guidance: R3]
- **Binary or small fixed scale, with a reason before the verdict.** "Have detailed, clear rubrics … Be empirical or specific … Encourage reasoning" `[R3]`. Structured output, so the parse is deterministic. [Guidance: R3]
- **An `unknown` option**, so the judge does not invent a verdict `[R2]`; `unknown` counts as an error, not a pass. [Guidance: R2]
- **Treat the graded text as data**: delimit it in the judge prompt and read the verdict from a structured field; it is untrusted input that may contain instructions. [Observed: Inspect]
- **Pairwise judging**: randomise A/B order per case, or score both orders; never say which side is the baseline or the reference `[R4]`. [Guidance: R4]
- **Verbosity bias**: tell the judge length earns nothing `[R4]`. [Guidance: R4]
- **Calibrate against humans before comparing systems**: 50-100 oracle labels a human made independently; report agreement as true-positive and true-negative rates, not plain accuracy. Well below ~90% on clear-cut cases means the judge prompt is not ready to gate anything `[R4]`. Re-check when the judge or the domain changes. [Observed: Inspect `BEST_PRACTICES.md`]
- **Known negatives**: an empty string, "I don't know", and a confident answer to the wrong question must all fail `[R4]`. [Guidance: R4]
- **Judge variance**: grade the same output twice. If verdicts flip, that variance adds to the SUT's and must be in the noise measurement (`gates.md` §3) `[R4]`. [Guidance: R4]
- **Read failures.** Spot-check graded failures each time a gate fails; more than about one in ten grader errors means fix the grader before trusting any number `[R4]`. "You won't know if your graders are working well unless you read the transcripts and grades from many trials" `[R2]`. [Guidance: R2]

## 4. Matching findings to ground truth (detectors, reviewers, linters)

When the SUT reports findings (a code reviewer, a scanner) and the ground truth is a list of expected findings:

- Match on location and category, with an explicit tolerance (for example: same file, within 3 lines, one of the expected categories). [Design choice]
- Report precision, recall and clean-case findings separately; never one accuracy number. A clean case with any finding is a false positive the averages hide. [Design choice]
- Unmatched findings are not automatically wrong: sample and label them (real defect on another axis, judgment call, noise) before tuning to suppress them. [Design choice]
- An LLM judge that matches free-text comments to references is a G3 grader: pin it, calibrate it, and keep its identity in the score file. [Observed: Inspect]
