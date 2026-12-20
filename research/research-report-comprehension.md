# Report comprehension: evidence-based readability rules for visual-report

Date: 2026-12-21. Keys: `[RQ-n]` for sources new to this file; `RCn` for sources already in
`research/research-report-cognition.md`. Skill: `skills/visual-report/`.

## 1. Scope and reading depth

The question: which readability rules, each backed by a source, should the visual-report renderer and its writing
rules follow, and where does the skill fall short of them today? The work gathered 24 guidelines, checked the skill
against each, and computed colour contrast for the shipped tokens.

**How this file relates to `research-report-cognition.md`.** That file (keys `RC1`–`RC56`) collected the cognition,
scanning, dashboard and colour evidence behind arbiter's report redesign. This file does not repeat its findings. Where
a guideline here rests on a source it already holds, the finding cites the `RC` key and adds only what is new. The new
material is mostly concrete thresholds and standards the earlier file did not hold: sentence-length caps, WCAG
contrast, reflow and target size, phone tables, status tags, bullet graphs, and two studies on hedging and citations.
One earlier gap closes: AR 25-50 (`RC56`), tagged `[unverified]` there, was read here for §1-38b and §1-39b(2).

| Depth | Sources |
|---|---|
| read for the cited point (standards, design systems, NN/g articles) | [RQ-1]–[RQ-15], [RQ-19]–[RQ-21], [RQ-24], [RQ-25]; RC15, RC20, RC22, RC23, RC30, RC33, RC56 (§1-38b, §1-39b(2)) |
| paper landing page or abstract; full text not confirmed | [RQ-16], [RQ-17], [RQ-22], [RQ-23]; RC10 (via the linked PDF), RC11 (VAD book page) |
| abstract only (full text behind a bot wall) | [RQ-18] |
| cited, not opened | RC14 (Healey & Enns: the author's site returned 403; cited through the TVCG DOI only) |
| computed in the session | WCAG relative-luminance contrast of the shipped colour tokens (finding 10) |
| not read | the full text of [RQ-18]; Tufte's site (403; dropped) |

## 2. Findings

1. **Put the answer in the first sentence (BLUF).** AR 25-50 §1-38b requires the main point at the beginning and
   writing a reader understands "in a single rapid reading" (RC56). NN/g says the same for web text [RQ-25] (also
   RC24, cognition F23). Skill: followed (`writing.md` rule 1).
2. **Assume the reader scans; start each line with the words that carry it.** Readers get through at most 28% of a
   page's words, and 20% is more likely [RQ-1]. Scanners judge list items by their first ~11 characters, about two
   words [RQ-2]. The F-pattern appears when text gives the eye no signals (RC22, cognition F21). Skill: partly; it
   asked for a verb first in `@needs` only.
3. **Write concise, scannable, objective text.** Concise +58%, scannable +47%, objective +27%, all three +124%;
   promotional wording hurt (RC20, cognition F19). Skill: partly; it banned verdict words in PR recaps only.
4. **Keep sentences short, at about 15–20 words.** AR 25-50 §1-39b(2) sets an average of about 15 words (RC56).
   ASD-STE100 caps procedure sentences at 20 words and descriptive sentences at 25 [RQ-3]. digital.gov asks for one
   idea per sentence [RQ-4]. Skill: partly; the budget was 28 words.
5. **Title panels as the reader's questions.** digital.gov recommends question headings when you know what the reader
   will ask [RQ-5]. Skill: followed (`writing.md`, panels are questions).
6. **Write numbers as numerals, with a unit and an origin.** In eye-tracking, numerals catch scanning eyes better than
   spelled-out numbers [RQ-6]. Few's pitfall #2 is inadequate context for the data (RC15). Skill: partly; origin only.
7. **Hide detail in folds, never a blocker.** Progressive disclosure makes interfaces easier to learn and less
   error-prone (RC23, cognition F22). On mobile, defer secondary content [RQ-7]. Skill: followed (blocked stages
   never fold, checked).
8. **Keep the first phone screen self-sufficient.** On mobile, short simple text is understood as well as on a
   desktop, but readers slow down on difficult text [RQ-8]. An earlier study found comprehension fell on small
   screens [RQ-9]. The first screen should hold the conclusion, the status and the start of `@needs`. Skill: partly;
   nothing bounded the prose above `@needs`.
9. **Never let colour be the only signal.** WCAG 2.2 SC 1.4.1 (RC30, cognition F30). GOV.UK Tag: "Do not use colour
   alone to convey information" [RQ-10]. Skill: followed.
10. **Give text at least 4.5:1 contrast.** WCAG 2.2 SC 1.4.3 [RQ-11]. Computed: `.need-fix .kind` used `blocked`
    `#d55e00` on white at 13.5px, 3.87:1; `partial` `#e69f00` is 2.25:1 and `optional` `#56b4e9` 2.31:1 on white.
    Skill: not met for `need-fix` text.
11. **Give a data-bearing fill or stroke at least 3:1.** WCAG 2.2 SC 1.4.11 [RQ-12]. Skill: partly; bars passed
    because their value is printed beside them.
12. **At 320 CSS px, nothing scrolls sideways except a data table or a diagram.** WCAG 2.2 SC 1.4.10 [RQ-13].
    Skill: partly; pages were checked at 390px only.
13. **Make tap targets at least 24×24 px.** WCAG 2.2 SC 2.5.8 [RQ-14]. Skill: not met; the `@needs` checkbox was
    18×18.
14. **Status tags are short adjectives, are not interactive, and come in few states.** GOV.UK Tag uses adjectives,
    never links or buttons, and sometimes one status is enough [RQ-10]. Few's bullet-graph spec allows at most 5
    qualitative states, ideally 3 [RQ-15].
15. **Encode quantity as position or length on a common scale, never angle or area.** Cleveland & McGill 1984 (RC10)
    and Munzner's channel ranking (RC11), cognition F11–F12. Skill: followed.
16. **Show a value against its target as a bullet graph, not a dial.** Few built the bullet graph "to replace the
    meters and gauges"; its ranges use one hue in different intensities so they survive colour blindness [RQ-15].
17. **Reserve salient colour for the few items that must pop out.** Pop-out weakens as more distractors share the
    feature (RC14, not opened; cognition F18). Few's pitfalls #10 and #12 are weak highlighting and overused colour
    (RC15). Skill: followed (`emph` at most 2).
18. **Minimise edge crossings first.** Of the aesthetics tested, crossings had the largest effect on comprehension
    [RQ-16]; a 2024 survey repeats this [RQ-17]. Skill: followed (layout ranks crossings first).
19. **On phones, use compact table cells and frozen headers.** In a study with 590 participants and 14k trials,
    smaller cell padding and frozen headers made table tasks faster on mobile [RQ-18] (abstract only). Freezing the
    first column too is `[INFERENCE]` from "frozen headers". Skill: not met; tables scrolled with nothing pinned.
20. **Use a summary list for key facts.** GOV.UK uses it to "show information as a list of key facts" [RQ-19]. Skill:
    followed (`@facts`).
21. **Show progress as counted units, and show when the status was last updated.** Determinate indicators raise
    satisfaction and willingness to wait; waits over 10 s need an estimate [RQ-20]. Visibility of system status is
    heuristic #1 [RQ-21]. An agent run has no honest total time, so count units ("12 of 20"). This partly conflicts
    with [RQ-20], which favours percent-done bars; the skill keeps its ban on percent over unknown totals.
22. **State uncertainty in plain first-person words.** In a pre-registered study (N=404), "I'm not sure, but…"
    reduced over-reliance and raised accuracy; general-perspective hedges had weaker effects [RQ-22]. Skill: partly;
    it had tags (`[INFERENCE]`) only.
23. **Cite only sources you opened, and make each one checkable.** Citations raised trust even when they were random;
    trust fell when readers checked them [RQ-23]. Skill: partly; a strength chip, but no record of what was read.
24. **Use a colour-blind-safe palette.** Okabe & Ito (RC33, cognition F58). Skill: followed.

Avoid: dial or radial gauges [RQ-15], RC10; pie and donut charts [RQ-24]; traffic-light dots (RC30, colour only);
percent bars over unknown totals and single ETAs (finding 21); status text below 4.5:1 [RQ-11]; clickable chips
[RQ-10]; more than 5 states in one widget [RQ-15]; raw logs in the main column [RQ-7], [RQ-13]; decoration with no
data (RC15, pitfall #11).

## 3. What the skill changed

Findings 14, 16 and 21 (chips, bullet-graph gauges, `updated=`, k-of-n phases) shipped with the dashboard widgets
before this file. This round closed the rest:

| Finding | Change | Where |
|---|---|---|
| 2 | A heading, `@needs` instruction or stage name opening with filler ("There is", "Note that", …) warns | `writing.md` rule 3; `validate.mjs` |
| 3 | Promotional words warn in every kind | `writing.md` rule 4; `validate.mjs` |
| 4 | `sentence-words` 28 → 25; `why-words` 20 for `why` cells | `DESIGN.md` budgets; `writing.md` rule 2 |
| 6 | Numerals, not number words | `writing.md` rule 6 |
| 8 | More than `pre-needs-words` (80) words of prose before `@needs` warns | `DESIGN.md`; `writing.md` rule 15 |
| 10 | Status-coloured text uses the `-ink` tokens; a test fails on a raw status colour in `color` or `--tone` | `page.css`, `diagram.css` |
| 12 | Pages are checked at 320, 390 and 1440 px | `SKILL.md` step 6; `DESIGN.md` Responsive |
| 13 | The `@needs` checkbox sits in a 24×24 px label | `components.mjs`, `page.css` |
| 19 | Frozen table header; frozen first column below 600 px | `page.css`; `DESIGN.md` Tables |
| 22 | A conclusion resting on unverified work says so in first person | `writing.md` rule 11; `kinds.md` |
| 23 | `@source checked=` records what was read; `checked=unverified` cannot back a primary claim (error) | `registry.mjs`, `validate.mjs`; `writing.md` rule 12 |

## 4. Not read

- The full text of the WWW '23 table study [RQ-18]: behind a bot wall; only the abstract was read.
- Healey & Enns 2012 (RC14): the author's site returned 403; cited through the TVCG DOI, not opened.
- Tufte's site returned 403 and was dropped.
- Effect sizes for [RQ-16], [RQ-17], [RQ-22] and [RQ-23] were taken from their landing pages or abstracts.

## 5. Sources

New in this file:

| Key | Source | Author / owner | URL |
|---|---|---|---|
| RQ-1 | How little do users read | NN/g | https://www.nngroup.com/articles/how-little-do-users-read/ |
| RQ-2 | First 2 words, a signal for scanning | NN/g | https://www.nngroup.com/articles/first-2-words-a-signal-for-scanning/ |
| RQ-3 | ASD-STE100 writing rules: sentences | ASD | https://asdste-100.com/writing-rules/sentences |
| RQ-4 | Plain language: clear and short | digital.gov | https://digital.gov/guides/plain-language/writing/clear-short |
| RQ-5 | Plain language: headings | digital.gov | https://digital.gov/guides/plain-language/design/headings |
| RQ-6 | Web writing: show numbers as numerals | NN/g | https://www.nngroup.com/articles/web-writing-show-numbers-as-numerals/ |
| RQ-7 | Defer secondary content for mobile | NN/g | https://www.nngroup.com/articles/defer-secondary-content-for-mobile/ |
| RQ-8 | Mobile content (2016) | NN/g | https://www.nngroup.com/articles/mobile-content/ |
| RQ-9 | Mobile content is twice as difficult (2010) | NN/g | https://www.nngroup.com/articles/mobile-content-is-twice-as-difficult/ |
| RQ-10 | Tag component | GOV.UK Design System | https://design-system.service.gov.uk/components/tag/ |
| RQ-11 | Understanding SC 1.4.3 Contrast (Minimum) | W3C, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html |
| RQ-12 | Understanding SC 1.4.11 Non-text Contrast | W3C, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html |
| RQ-13 | Understanding SC 1.4.10 Reflow | W3C, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/reflow.html |
| RQ-14 | Understanding SC 2.5.8 Target Size (Minimum) | W3C, WCAG 2.2 | https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html |
| RQ-15 | Bullet Graph Design Specification | Stephen Few | https://www.perceptualedge.com/articles/misc/Bullet_Graph_Design_Spec.pdf |
| RQ-16 | Which aesthetic has the greatest effect on human understanding? (1997) | Helen Purchase | https://link.springer.com/chapter/10.1007/3-540-63938-1_67 |
| RQ-17 | Graph readability study (2024), *Computer Graphics Forum* | Di Bartolomeo et al. | https://onlinelibrary.wiley.com/doi/full/10.1111/cgf.15073 |
| RQ-18 | Tables on mobile: cell padding and frozen headers (WWW '23; abstract) | ACM | https://dl.acm.org/doi/10.1145/3543507.3583506 |
| RQ-19 | Summary list component | GOV.UK Design System | https://design-system.service.gov.uk/components/summary-list/ |
| RQ-20 | Progress indicators | NN/g | https://www.nngroup.com/articles/progress-indicators/ |
| RQ-21 | Ten usability heuristics | NN/g | https://www.nngroup.com/articles/ten-usability-heuristics/ |
| RQ-22 | First-person uncertainty and over-reliance (FAccT 2024) | Kim et al. | https://dl.acm.org/doi/10.1145/3630106.3658941 |
| RQ-23 | Citations and trust in AI answers (AAAI 2025) | Ding et al. | https://arxiv.org/abs/2501.01303 |
| RQ-24 | Save the pies for dessert | Stephen Few | https://www.perceptualedge.com/articles/visual_business_intelligence/save_the_pies_for_dessert.pdf |
| RQ-25 | Inverted pyramids in cyberspace | NN/g | https://www.nngroup.com/articles/inverted-pyramids-in-cyberspace/ |

Already in `research-report-cognition.md`, with the link used this time:

| Key | Title | URL |
|---|---|---|
| RC10 | Cleveland & McGill 1984, Graphical Perception | https://thork.people.uic.edu/fair/cleveland&mcgill_jasa84.pdf |
| RC11 | Munzner, Visualization Analysis & Design, ch. 5 | https://www.cs.ubc.ca/~tmm/vadbook/ |
| RC14 | Healey & Enns 2012, Attention and Visual Memory in Visualization (not opened) | https://doi.org/10.1109/TVCG.2011.127 |
| RC15 | Few, Common Pitfalls in Dashboard Design | https://www.perceptualedge.com/articles/Whitepapers/Common_Pitfalls.pdf |
| RC20 | Morkes & Nielsen, Concise, scannable and objective | https://www.nngroup.com/articles/concise-scannable-and-objective-how-to-write-for-the-web/ |
| RC22 | F-shaped pattern of reading | https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/ |
| RC23 | Progressive disclosure | https://www.nngroup.com/articles/progressive-disclosure/ |
| RC30 | WCAG 2.2 Understanding SC 1.4.1 Use of Color | https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html |
| RC33 | Okabe & Ito, Color Universal Design | https://jfly.uni-koeln.de/color/ |
| RC56 | AR 25-50, Preparing and Managing Correspondence (now read: §1-38b, §1-39b(2)) | https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN42124-AR_25-50-007-WEB-13.pdf |
