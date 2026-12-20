# Plan gaps (plan-judge)

Check the plan against each gap kind below. Write each gap as `GAP-<KIND>: <plan line> — <exact fix>`, quoting the plan
line and naming the exact text to add or change.

- `GAP-IMPACT`: an `## Impact` item that did not land as an AC, an Out of scope line, a behaviour-change line or a
  question.
- `GAP-AC`: an AC not written as a test path in the grammar of `ac-grammar.md`, or without a test layer or an example.
- `GAP-EXAMPLE`: an AC with a numeric limit whose examples lack a boundary pair (the value at the limit and one past it).
- `GAP-CONTRA`: two Decisions or rules that conflict.
- `GAP-UNKNOWN`: an assumption, or a decision the owner model made, that is not shown under `## Veto` or
  `## Assumptions`.
- `GAP-OOS`: an Out of scope item missing its `not now` or `never` tag.
- `GAP-WHY`: a missing Why or Appetite.

Verdict: `CLEAR` when there are no gaps, else `GAPS`.
