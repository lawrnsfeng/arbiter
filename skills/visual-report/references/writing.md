# Writing rules

The validator checks the rules marked (checked); the rest are on you.

1. **Conclusion first.** The first paragraph under the title is the answer, in at most 3 sentences (checked). Up to 4
   reasons follow as a flat list (checked).
2. **Short sentences.** At most 28 words each (checked, `budgets.sentence-words`). One idea per sentence.
3. **One term per thing.** Pick a name for each part and keep it in the prose, the diagram labels and the steps.
4. **Numbers carry a unit and an origin.** `@bars` needs `origin=` (checked). In prose, say "measured", "from git",
   "estimated" or cite the source.
5. **Recompute derived numbers.** Totals, percentages and differences are computed from the numbers shown, not copied
   from memory.
6. **Panels are questions.** "What changed?", "How was it checked?", "What should we do?".
7. **Refer to panels by label, not position.** "See *How was it checked?*", never "see below".
8. **Status is a glyph and a word.** Use the directive values (`done`, `partial`, `met`, `at-risk` …); the renderer adds
   glyph and colour. Never write a status as colour or emoji alone.
9. **Mark what you did not verify.** `[INFERENCE]` for your own deduction, `[unverified]` for a source you did not open.
10. **Report only verification you ran.** Every command in `@facts` or a code block ran in this session, and its result is
    copied from its output.
11. **Needs-you items start with a verb.** At most 8 words of instruction (checked); the reason goes in the `why` cell.
12. **No verdicts in a PR recap** (checked): describe what changed and what to check.
