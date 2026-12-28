# fixture-counter-list: obligations matrix

Source: `research/examples/ui-fuzzing/req.md` · design only (`--design-only`): no test code written. Harness: existing `pw/` Playwright Test (rule 1) plus `e2e/bombadil/fixture-counter-list.spec.ts` (rule 2b).

| Obligation | Clause | Example · entry point · layer | Kind / technique | Action | Test | U | P | S | N | Determinism (seed · clock · fault) | Risk | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| O1 | C1 | — · — · e2e | must-not / UIPBT | none | T7 | —: no counter value is specified | — | — | property o1_counter_never_throws: no uncaught exception in any reached state | Bombadil: no seed in 0.9.0; trace kept, `--reproduce` replay · clock: none · fault: none | M | open |
| O2 | C1 | — · — · e2e | must-not / UIPBT | none | T8 | — | — | — | property o2_counter_with_label_never_throws: no uncaught exception in any reached state | Bombadil: no seed in 0.9.0; trace kept, `--reproduce` replay · clock: none · fault: none | M | blocked-on Q1 |
| O3 | C1 | — · — · e2e | must-not / UIPBT | none | T9 | — | — | — | no unhandled rejection and no console.error in any reached state | Bombadil: no seed in 0.9.0; trace kept, `--reproduce` replay · clock: none · fault: none | L | blocked-on Q2 |
| O4 | C1 | — · — · e2e | must-not / EP | none | T1 | —: no counter value is specified | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O5 | C1 | — · — · e2e | must-not / EP | none | T2 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O6 | C1 | — · — · e2e | boundary / BVA | none | T1 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O7 | C1 | — · — · e2e | boundary / BVA | none | T5 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q6 |
| O8 | C1 | — · — · e2e | fault-checklist / EG (class 6) | none | T3 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O9 | C1 | — · — · e2e | fault-checklist / EG | none | T4 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O10 | C1 | — · — · e2e | unhappy / EG (class 1) | none | T6 | — | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q1 |
| O11 | C2 | — · — · e2e | happy / EP | none | T10 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | no request other than the GET of the page; 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O12 | C2 | — · — · e2e | property / UIPBT | none | T11 | in every state where the list view is shown: the single integer in #badge == count of listitem in the Items list | — | — | property o12_badge_equals_rows never violated | Bombadil: no seed in 0.9.0; trace kept, `--reproduce` replay · clock: none · fault: none | H | open |
| O13 | C2 | — · — · e2e | flow / UC | none | T12 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | no request other than the GET of the page; 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O14 | C2 | — · — · e2e | state / ST | none | T13 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O15 | C2 | — · — · e2e | state / ST | none | T14 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O16 | C2 | — · — · e2e | state / ST | none | T15 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O17 | C2 | — · — · e2e | state / ST | none | T16 | the single integer in #badge == count of listitem in the Items list | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O18 | C2 | — · — · e2e | boundary / BVA | none | T17 | list of badge integers == list of row counts after every Delete; final row count 0 and badge 0 | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O19 | C2 | — · — · e2e | fault-checklist / EG | none | T18 | the single integer in #badge == count of listitem in the Items list after the reload | —: either answer to Q4 keeps the equality | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O20 | C2 | — · — · e2e | unhappy / EG (class 5) | none | T19 | the single integer in #badge == count of listitem in the Items list in the list view | — | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O21 | C2 | — · — · e2e | unhappy / EG (class 5) | user-message | T20 | <specified not-found response, Q8> | — | — | — | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q8 |
| O22 | C2 | — · — · e2e | partition / EP | none | T21 | #badge text exactly the decimal row count | — | — | — | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | L | blocked-on Q7 |
| O23 | C3 | — · — · e2e | happy / EP | none | T12 | row count after == row count before − 1 | —: requirements specify no persistence (Q4) | — | no request other than the GET of the page; row count never lower than before − 1; 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O24 | C3 | — · — · e2e | partition / EP | none | T22 | row count after == before − 1 for each position | —: requirements specify no persistence (Q4) | — | row count not lower than before − 1; 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O25 | C3 | — · — · e2e | boundary / BVA | none | T17 | row counts [2→1, 1→0]: each step decreases by exactly 1 | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O26 | C3 | — · — · e2e | partition / EP | none | T23 | row count after == before − 1 | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | open |
| O27 | C3 | — · — · e2e | state / ST | none | T14 | row count after == before − 1 | —: requirements specify no persistence (Q4) | — | 0 pageerror events on the page for the whole test | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | open |
| O28 | C3 | — · — · e2e | property / UIPBT | none | T24 | — | — | — | property o28_delete_removes_one_row never violated | Bombadil: no seed in 0.9.0; trace kept, `--reproduce` replay · clock: none · fault: none | H | blocked-on Q5 |
| O29 | C3 | — · — · e2e | happy / EP | none | T25 | the deleted row's link name is absent; the other rows' names remain in their order | — | — | no other row removed | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | H | blocked-on Q3 |
| O30 | C3 | — · — · e2e | happy / EP | none | T26 | row count after reload == before − 1 | <Q4> | — | — | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q4 |
| O31 | C3 | — · — · e2e | unhappy / EG (class 12) | none | T27 | <Q4> | <Q4> | — | — | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q4 |
| O32 | C3 | — · — · e2e | unhappy / EG (class 6) | none | T28 | <Q9> | — | — | — | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q9 |
| O33 | C4 | — · — · e2e | must-not / EP | none | T29 | row count unchanged | — | — | no row removed or added | seed: fresh context, app's fixed list (no seed surface) · clock: none used · fault: none | M | blocked-on Q5 |

## Per-technique coverage

Covered = obligation open with a running test; blocked obligations count as identified, not covered.

| Technique | Covered / identified | % |
|---|---|---|
| EP | 6 / 10 | 60% |
| BVA | 3 / 4 | 75% |
| DT | 0 / 0 | n/a: no clause has ≥2 interacting conditions |
| ST | 5 / 5 | 100% |
| UC | 1 / 1 | 100% |
| PICT | 0 / 0 | n/a: single static page, no environment or config parameters in the requirements |
| EG | 4 / 8 | 50% |
| PBT | 0 / 0 | n/a: stateful property is carried by UIPBT (O12) |
| UIPBT | 2 / 5 | 40% |
| MR | 0 / 0 | n/a: every expected output is exact (counts); no oracle problem |

## Unhappy taxonomy (unhappy.md §10)

| # | Class | C1 | C2 | C3 | C4 |
|---|---|---|---|---|---|
| 1 | Invalid input | O10 (blocked Q1) | na: badge takes no input | na: Delete takes no input | O33 (blocked Q5) |
| 2 | Missing / empty | na: counter has no required input; empty = initial state covered by O4 | O18 (0 rows) | O25 (last row); 0 rows na: no Delete control | na: complement response unstated; all classes wait on Q5 (O33) |
| 3 | Boundary / overflow | O6, O7 (blocked Q6) | O18 (lower edge 0); upper edge na: no add-row surface | O25; upper edge na: no add-row surface | na: complement response unstated; all classes wait on Q5 (O33) |
| 4 | Unauthenticated / unauthorized | na: no auth in the surface or requirements | na: no auth | na: no auth | na: complement response unstated; all classes wait on Q5 (O33) |
| 5 | Not found | na: no identifiers addressed by the counter | O20, O21 (blocked Q8) | O20 (deleted row's detail) | na: complement response unstated; all classes wait on Q5 (O33) |
| 6 | Conflict / duplicate | O8 (rapid repeat) | na: no unique keys | O32 (blocked Q9) | na: complement response unstated; all classes wait on Q5 (O33) |
| 7 | Dependency down | na: static page, no dependency or network call after load | na: no dependency | na: no dependency | na: complement response unstated; all classes wait on Q5 (O33) |
| 8 | Dependency slow | na: static page, no dependency or network call after load | na: no dependency | na: no dependency | na: complement response unstated; all classes wait on Q5 (O33) |
| 9 | Dependency returns garbage | na: static page, no dependency or network call after load | na: no dependency | na: no dependency | na: complement response unstated; all classes wait on Q5 (O33) |
| 10 | Partial failure | na: counter action is a single in-page step | na: badge update is not a multi-step write | na: Delete is one in-page step | na: complement response unstated; all classes wait on Q5 (O33) |
| 11 | Timeout (own deadline) | na: no own deadline specified | na: no deadline | na: no deadline | na: complement response unstated; all classes wait on Q5 (O33) |
| 12 | Concurrent modification / race | na: single page, no shared state | O31 (blocked Q4) | O31 (blocked Q4) | na: complement response unstated; all classes wait on Q5 (O33) |
| 13 | Resource exhaustion | na: no quota or limit specified | na: no limit specified | na: no limit specified | na: complement response unstated; all classes wait on Q5 (O33) |
| 14 | Retries exhausted | na: no retry specified | na: no retry | na: no retry | na: complement response unstated; all classes wait on Q5 (O33) |

Taxonomy: 56 / 56 cells filled (obligation or na), 100%.

## Fault checklist (techniques.md §2.9)

- double submit / double click: O8 (counter), O32 (Delete, blocked Q9)
- back button after submit: O15, O16, O27
- refresh mid-flow: O9, O19, O30 (blocked Q4)
- two tabs: O31 (blocked Q4)
- Unicode, RTL, emoji, very long strings: O10 (blocked Q1); UIPBT O2 (blocked Q1)
- session expiry, slow/500/timeout dependency, partial network failure, timezone/DST, clock skew, offline, quota, stale cache: na: static page, no session, no dependency, no time-dependent behaviour

## Open questions

- Q1: Is the Label text field (inside the Counter section) part of "the counter" for C1, so that typing, Unicode/emoji, long strings and keys in it must never throw? (blocks O2, O10)
- Q2: Does "throws" cover only uncaught exceptions, or also unhandled promise rejections and console.error output? (blocks O3)
- Q3: Must Delete remove the row whose Delete was activated (others kept, in order), or only some one row? (blocks O29)
- Q4: Is a deletion persisted across reload, or across a second tab of the same origin? (blocks O30, O31)
- Q5: Complement of C3: may any action other than Delete (open a detail, Back, browser back/forward, reload, counter actions) remove or add a row? (blocks O28, O33)
- Q6: What is the counter's range (min, max), and inclusive or exclusive? Needed for max / max+1 boundaries of C1. (blocks O7)
- Q7: Badge text format: exactly the decimal integer ("3"), or may it carry words or other characters? Is the badge required to be in decimal? (blocks O22)
- Q8: What must the detail view show for a row that was deleted (not-found message, redirect to list, empty title)? (blocks O21)
- Q9: Does a double-click on one Delete count as one deletion or two? (blocks O32)
- Q10: Does "never throws" (C1) extend to the list/detail code? The Bombadil spec re-exports the defaults, whose noUncaughtExceptions watches the whole page; a defaults-only violation outside the counter is reported but mapped to no obligation until answered. (blocks none; see text)

## Channel inventory

- ui: `#count` output, `#badge`, Items list rows (`listitem` in the Items `list`), detail heading
- url: location hash (`#list`, `#detail-<n>`)
- browser history: back / forward entries
- pageerror: uncaught exceptions (Playwright `page.on('pageerror')`; Bombadil `noUncaughtExceptions`)
- console: `console.error` (Q2)
- http: requests to `:8931` (only the GET of the page expected)
- persisted store: none known; localStorage/sessionStorage unknown (Q4)

## Harness notes

- Existing harness `pw/` (Playwright Test, `baseURL http://localhost:8931`, no `webServer`): the server starts outside it with `python3 -m http.server 8931 --directory app`. Tests add a global after-each that fails on any `pageerror` (step 8); the existing config has none.
- Locators: buttons and links by role; rows by `listitem` role inside the Items `list`. `#badge` and `#count` have no role or test id: id locators, a harness gap to raise with the app owner.
- No seeding surface: every test starts in a fresh browser context against the app's fixed initial list and never asserts its size (the requirements do not state it).
- `e2e/bombadil/fixture-counter-list.spec.ts` re-exports `@antithesishq/bombadil/browser/defaults` and exports `o1_counter_never_throws`, `o12_badge_equals_rows`; `o2`, `o3`, `o28` stay unexported with a `blocked-on Q<n>` comment. Defaults-only violations are reported, mapped to no obligation (Q10).
- No `## Examples` or `## Entry points` in the requirements; no `e2e/features/README.md` map.
