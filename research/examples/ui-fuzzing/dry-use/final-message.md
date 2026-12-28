## e2e-design: fixture-counter-list
Clauses: 4 (1 derived) · Obligations: 33 (8 unhappy, 6 must-not) · Tests: 29 · Blocked: 12 · NA: 43 (taxonomy cells; 0 obligations)
Technique coverage: EP 60% · BVA 75% · DT n/a · ST 100% · flows 100% · taxonomy 100% (per matrix)
### Open questions
- Q1: Is the Label text field in the Counter section part of "the counter" for C1? (blocks O2, O10)
- Q2: Does "throws" mean only uncaught exceptions, or also unhandled promise rejections and `console.error`? (blocks O3)
- Q3: Must Delete remove the row whose Delete was activated, keeping the other rows in order? (blocks O29)
- Q4: Does a deletion survive a reload, or show up in a second tab? (blocks O30, O31)
- Q5: This is the complement of C3. May any action other than Delete remove or add a row? (blocks O28, O33)
- Q6: What is the counter's min/max range, and are the bounds inclusive? (blocks O7)
- Q7: Must the badge text be exactly the decimal integer? (blocks O22)
- Q8: What must the detail view show for a deleted row? (blocks O21)
- Q9: Does a double-click on one Delete count as one deletion or two? (blocks O32)
- Q10: Does C1 cover list/detail code too? The Bombadil defaults watch the whole page, so a violation only the defaults catch is reported but mapped to no obligation. (blocks none)
### Spec violations found (tests left failing)
- none: not run (`--design-only`)
### Run
`python3 -m http.server 8931 --directory app & cd pw && npx playwright test fixture-counter-list.spec.ts` · before the change: n/a, behaviour already exists | after: 3 runs · not run: --design-only · flaky: not run: --design-only
Exploration: `mkdir -p /tmp/e2e-uifuzz/bombadil && CHROME=~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome bombadil browser test --headless --time-limit 2m --output-path /tmp/e2e-uifuzz/bombadil/fixture-counter-list-<run> http://localhost:8931 e2e/bombadil/fixture-counter-list.spec.ts` · runs 0 (not run: --design-only) · violations 0 (traces: none)
Files: /tmp/e2e-uifuzz/fixture-counter-list.obligations.json, /tmp/e2e-uifuzz/fixture-counter-list.matrix.md (not written, per --design-only: pw/fixture-counter-list.spec.ts, e2e/bombadil/fixture-counter-list.spec.ts)

**What the dry run showed about the skill:**
- **UIPBT obligations:** there are 5 with `"technique": "UIPBT"`, which meets the target of at least 2. Two can run now: O1 (counter-only actions) and O12 (badge equals rows, using the defaults). The other three wait on Q1, Q2 and Q5.
- **No-throw clause vs re-exported defaults:** rule 2b makes the spec re-export the defaults. Those defaults include `noUncaughtExceptions` across the whole page, which is wider than C1's "the counter". To stay inside C1, I limited O1 to a `counterActions` export and logged Q10. The skill does not say how to scope a must-not clause when the defaults reach further than the clause.
- **No seed data:** the skill assumes tests can seed their own data. This static fixture has no way to do that, so tests start from the fixed list and never check its size.
- **Matrix stats:** the skeleton's `NA: h` has no defined unit. I counted taxonomy cells. "flows" maps to `UC`, which only O13 carries.

I wrote no test code and ran nothing, per `--design-only`. I read `app/index.html` only to find the controls and locators, never to set expected values. No `e2e-judge` design-stage review has run yet.