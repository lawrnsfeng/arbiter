---
name: plan-intent
description: Turn an owner's intention into a clarified, testable plan with the owner in the loop - an owner model that decides what the owner's leans already answer and asks only what it cannot (taste on an unknown axis, cost, irreversible changes, conflicting leans), a blast-radius scout before the first question, rounds of gated questions with an "Explain deeper first" ladder, a veto deck for the model's decisions, acceptance criteria written as test paths (feature › rule › case), a blind plan judge, and a visual plan report after every round. Plans are throwaway state outside the repository; the filed issue or printed draft is the only output. Use when asked to plan, clarify, spec out or scope a change before building it.
argument-hint: "<intention text> [--state-dir DIR] [--host FILE] [--copy-to DIR]"
---

# plan-intent

Run this procedure in the main session: only the main session can ask the owner. The agents it spawns (`impact-scout`,
`intent-planner`, `plan-judge`) never ask, never edit the repository and never file anything.

References, read in this order:
- `references/round.md`: the per-round protocol and the report shape `intent-planner` returns.
- `references/owner-model.md`: the owner model, the ask gate and the veto deck.
- `references/questions.md`: how a question is put to the owner, and the depth ladder.
- `references/ac-grammar.md`: acceptance criteria as test paths (feature › rule › case).
- `references/judge.md`: the gaps `plan-judge` checks.
- `references/report.md`: the plan report (visual-report kind `plan`).

## Inputs
- **Intention:** the owner's words, verbatim.
- **`--state-dir`:** default `${XDG_STATE_HOME:-~/.local/state}/plan-intent`.
- **`--host`:** a host file. It may add state-file sections, report sections, a DRAFT template and filing steps.
- **`--copy-to`:** a directory the rendered report is copied to.

## Procedure

0. **Owner model.** Run `arbiter owner show`. If the seed is empty, ask the owner one question with this recommended
   answer preselected: depth richer, breadth simpler, cost ask, reversibility ask. Run `arbiter owner seed` with the
   answer (`--depth … --breadth … --cost … --reversibility …`).
1. **State file.** Create `<state-dir>/<slug>.md`, where the slug is 3-5 kebab-case words from the intention. Its
   sections, in this order: `## Intent` (verbatim), `## Ledger`, `## Why`, `## Appetite`, `## Impact`, `## Facts`,
   `## Decisions`, `## Veto`, `## Examples`, `## Entry points`, `## Acceptance criteria`, `## Out of scope`,
   `## Assumptions`, `## Unknowns`, `## Round log`.
   - A host file may add sections; put them after `## Facts`.
   - If the state file already exists, resume from it.
   - Never put the state file in a repository.
2. **Round 0: blast radius.**
   - Spawn `impact-scout` with the intention and the repository root.
   - Write its `IMPACT:` list into `## Impact`.
   - Run `arbiter behaviours list <each directory in its DIRS:> --json > <state-dir>/<slug>.catalog.json`.
3. **Rounds.** Spawn `intent-planner` with this order:
   ```
   STATE: <state file path>
   HOST: <host file or none>
   OWNER: <output of arbiter owner show --context "<first line of ## Intent>">
   CATALOG: <catalog path>
   ```
   Continue the same agent across rounds where the harness allows it; otherwise spawn a fresh one on the state file.
   Act on its `STATUS:`:
   - `NEED_FACTS`: run its `BRIEFS:` as read-only scouts and write the answers into `## Facts`.
   - `ASK`: put its `QUESTIONS:` to the owner as `references/questions.md` says. Then put its `DECIDED:` items to the
     owner as the veto deck in `references/owner-model.md`.
   - `CONFIRM`: show the examples and the ACs, and ask: **Examples are right** / **Fix some** / explain.
   - `READY`: go to step 4.

   After each answer:
   - write the D-entry into `## Decisions` (question, chosen option, decided by, date, rejected options);
   - run `arbiter owner record` for each question with a tagged option (`references/owner-model.md`);
   - for each override, run `arbiter owner prefer` with the `LEARNED:` line the next round returns;
   - add a line to `## Round log`.
4. **Judge.** Spawn `plan-judge` with only the state file path and the draft. Return each gap to `intent-planner` as a
   `## Round log` line and run another round. The plan is approved only after a judge report with zero gaps
   (`VERDICT: CLEAR`).
5. **Report.** After every round, write `<state-dir>/plan-<slug>.vr.md` as `references/report.md` says. Render it with
   the visual-report skill: `node <visual-report>/renderer/bin/vr.mjs render <draft> [--copy-to DIR --keep-days 30]`
   (the HTML lands in `DIR/plan/`). On a render
   error, fix the draft from the diagnostics and render again before asking the owner anything.
6. **Hand-off.**
   - Without a host file: print the DRAFT.
   - With a host file: follow the host's filing steps.
   - Never write a spec, plan or acceptance-criteria file into a repository. The plan lives in the state directory and
     in what the host files (for example an issue); the dated why goes there too.
