# Writing rules

The validator checks the rules marked (checked); the rest are on you. Keys in brackets point to the evidence:
`[RQ-n]` in `research/research-report-comprehension.md`, `RCn` in `research/research-report-cognition.md`.

1. **Conclusion first.** The first paragraph under the title is the answer, in at most 3 sentences (checked). Up to 4
   reasons follow as a flat list (checked).
2. **Short sentences.** At most 25 words each (checked, `budgets.sentence-words`); a `why` cell is one reason of at
   most 20 words (checked, `budgets.why-words`). One idea per sentence. [RQ-3] [RQ-4], RC56
3. **Lead with the subject.** The first two words of a heading, a `@needs` row or a stage name say what it is about.
   Never open with filler: "There is", "This is", "It is", "Note that", "In order to", "Please" (checked, as a
   warning). Readers scan and judge a line by its start. [RQ-1] [RQ-2], RC22
4. **Plain, objective words.** No promotional words: "seamless", "robust", "powerful", "cutting-edge", "blazing",
   "world-class", "effortless", "revolutionary", "successfully" (checked in every kind, as a warning). State the
   measured fact instead. RC20
5. **One term per thing.** Pick a name for each part and keep it in the prose, the diagram labels and the steps.
6. **Numbers are numerals, with a unit and an origin.** Write "3 files", not "three files". `@bars` needs `origin=`
   (checked). In prose, say "measured", "from git", "estimated" or cite the source. [RQ-6], RC15
7. **Recompute derived numbers.** Totals, percentages and differences are computed from the numbers shown, not copied
   from memory.
8. **Panels are questions.** "What changed?", "How was it checked?", "What should we do?". [RQ-5]
9. **Refer to panels by label, not position.** "See *How was it checked?*", never "see below".
10. **Status is a glyph and a word.** Use the directive values (`done`, `partial`, `met`, `at-risk` …); the renderer
    adds glyph and colour. Never write a status as colour or emoji alone.
11. **Say what you did not verify, in first person.** When the conclusion rests on work you did not run or read, the
    conclusion says so plainly: "I did not run the e2e suite, so checkout on a phone is untested." Mark your own
    deduction `[INFERENCE]`. [RQ-22]
12. **Cite only what you opened, and say what you checked.** Every `@source` with `url=` carries `checked=`: the quote,
    table or section you read (checked, as a warning). A source you did not open is `checked=unverified`; it cannot
    be `strength=primary` or back a `primary` claim (checked). [RQ-23]
13. **Report only verification you ran.** Every command in `@facts` or a code block ran in this session, and its
    result is copied from its output.
14. **Needs-you items start with a verb.** At most 8 words of instruction (checked); the reason goes in the `why` cell.
15. **The first phone screen reaches `@needs`.** At most 80 words of prose (conclusion, reasons, paragraphs) come
    before it (checked, as a warning, `budgets.pre-needs-words`). [RQ-8] [RQ-9], RC24
16. **No verdicts in a PR recap** (checked): describe what changed and what to check.
