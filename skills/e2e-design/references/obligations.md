# Obligation format (shared by e2e-design and e2e-judge)

An **obligation** is one thing the system must do, or must not do, that one e2e test can check. It is a clause × coverage item × required action, with an expected outcome on every channel.
The designer writes the obligations and then the tests. The judge re-derives them without looking, then grades the suite against them. Both use this file's format and IDs, so their outputs can be diffed.

## IDs
- `C<n>`: atomic requirement clause, numbered in order of appearance in the requirements.
- `Q<n>`: open question: a requirement is ambiguous or silent.
- `O<n>`: obligation.
- `E<n>`: example: one concrete case from the requirements (given, when, then per channel), owner-approved or `unconfirmed`.
- `EN<n>`: entry point: one way a user reaches the behaviour (route or screen element, command, deep link, notification, retry, back/undo, second device).
- `M<n>`: code mutant (judge only).
- `SM<n>`: spec mutant (judge only).
- Test names follow feature › rule › case, as defined in `skills/plan-intent/references/ac-grammar.md`, for example `checkout › when the card is expired › returns 402 and creates no order`.
- Test names never carry obligation, AC or example IDs.
- Each test's obligations are recorded only in the `tests` array of `<slug>.obligations.json` (`file`, `title` = the full test path, and `obligations`).
  - One test covers **at most one** invalid or unhappy obligation (no masking).
  - It may cover several valid ones.

## Clause grammar (EARS)
Rewrite every clause into one EARS pattern, and keep the verbatim source sentence in `quote`:
- Ubiquitous: `THE SYSTEM SHALL <response>`
- Event: `WHEN <trigger> THE SYSTEM SHALL <response>`
- State: `WHILE <state> THE SYSTEM SHALL <response>`
- Unwanted behaviour: `IF <unwanted trigger> THEN THE SYSTEM SHALL <response>`
- Optional feature: `WHERE <feature> THE SYSTEM SHALL <response>`

Rules:
- Every conditional clause gets its complement clause. Mark it `"origin": "derived"`.
- If the requirements do not state the complement's response, raise a `Q`.
- Never fill a response in from the code, from the running app, or from "reasonable" defaults.

## Actions
Every obligation names exactly one primary action:

| `action` | Meaning | Primary channel |
|---|---|---|
| `none` | happy path: the specified result | U and P |
| `default` | early return or fallback with a specified value | U (exact default value) |
| `error` | specified error: status, machine-readable code, message | U (API status + code, UI message) |
| `delegate` | hands off to another component: retry, fallback provider, compensation | S (request journal: count, order, payload) |
| `user-message` | failure shown to the user | U (by role `alert`/`status` or accessible error message) |
| `emit` | failure sent to a sink: log, metric, span, error tracker, DLQ, outbox, mail, webhook | S (the named sink) |

## Channels
Every expected outcome is written per channel:
- **U** user-visible: UI text by role, HTTP status, body, error code.
- **P** persisted: state read back via reload or public API. Raw storage only when no public read exists; say why.
- **S** side-effect: the sinks named in the feature's channel inventory.
- **N** negative: what must not happen, over every channel in the inventory.

The **channel inventory** lists every DB table, queue, outbox, mail sink, webhook, third party, error tracker, metric and audit log the feature can touch. It is written once per feature.

## `obligations.json`
```json
{
  "source": "<path or issue URL of the requirements>",
  "slug": "<kebab-case feature name>",
  "channels": ["ui", "api", "db:orders", "queue:exports", "log", "tracker", "mail"],
  "examples": [
    {"id": "E1", "clause": "C1", "status": "approved | unconfirmed", "text": "<given …, when …, then U: … · P: … · S: … · N: …>"}
  ],
  "entry_points": [
    {"id": "EN1", "text": "<how the user reaches it>"}
  ],
  "clauses": [
    {"id": "C1", "origin": "explicit", "quote": "<verbatim requirement text>",
     "ears": "IF <trigger> THEN THE SYSTEM SHALL <response>"}
  ],
  "questions": [
    {"id": "Q1", "text": "<question>", "blocks": ["O4"], "answer": null}
  ],
  "obligations": [
    {
      "id": "O1",
      "clause": "C1",
      "kind": "happy | partition | boundary | decision | state | flow | combination | unhappy | must-not | property | metamorphic | fault-checklist",
      "technique": "EP | BVA | DT | CE | ST | UC | PICT | EG | PBT | UIPBT | MR",
      "example": "E1 | null",
      "entry_point": "EN1 | null",
      "layer": ["e2e"],
      "boundary_half": "format | behaviour | null",
      "source_clause": "C1 | null",
      "domain": "<generator domain, for property obligations; else empty>",
      "unhappy_class": null,
      "action": "none | default | error | delegate | user-message | emit",
      "precondition": "<seeded state>",
      "stimulus": "<the single When action or command sequence>",
      "expect": {"U": "<exact>", "P": "<exact>", "S": "<exact or empty>", "N": "<forbidden effects>"},
      "trigger_proof": "<for injected faults: how the test proves the fault fired, else empty>",
      "risk": "H | M | L",
      "status": "open | blocked-on Q1 | na: <reason>"
    }
  ]
}
```

Field rules:
- `unhappy_class` is the class number 1–14 from `unhappy.md` §10, or `null`.
- `expect.N` is empty only for `kind: happy` obligations whose clause names no forbidden effect.
- Every example maps to ≥1 obligation, and every entry point to ≥1 obligation. An example that contradicts its clause is a `Q`, never silently dropped.
- `layer` is `["e2e"]` unless the caller assigned layers (`--layers`); an obligation may carry several. The layer `contract` (consumer or schema tests against a mock server) may cover only obligations whose `boundary_half` is `format`; a `behaviour` obligation needs `e2e`.
- `boundary_half` is set only on obligations that split a service boundary; otherwise `null`.
- `property` obligations set `source_clause` (the clause the property comes from) and `domain` (the generator's input domain); other kinds leave them `null` and empty.
- `UIPBT` obligations have `kind: property` or `must-not`, set `source_clause`, set `domain` to the Bombadil action generators they use (`defaults` or the named exports), and carry `layer: ["e2e"]`.

Every author of tests adds entries to the top-level `tests` array, continuing the `T<n>` numbering:
`"tests": [{"id": "T1", "file": "<path>", "title": "<title>", "obligations": ["O1"], "layer": "e2e", "author": "<role>"}]`.

The judge adds these fields to each obligation in its own copy (for `tests`, use the designer's `T<n>` instead when its file exists):
`"tests": ["<file>::<test name>"]`, `"grade": "O0|O1|O2|O3"`, `"coverage": "hit|miss|not measured: <reason>"`,
`"mutants": {"killed_oracle": ["M3"], "killed_incidental": [], "survived": ["M4"]}`,
`"spec_mutants": {"distinguished": ["SM2"], "missed": []}`,
`"gap": null | "GAP-MISSING" | "GAP-ORACLE" | "GAP-UNREACHED" | "GAP-PSEUDO" | "GAP-QUESTION" | "GAP-FLAKY" | "GAP-FAILREASON" | "GAP-TAMPERED" | "GAP-EVIDENCE"`,
`"needed": "<exact assertion on which channel that would close the gap>"`,
`"origin": "blind | designer"`.

The judge's freeze and evidence records are defined in `../../e2e-judge/references/evidence.md`.

## `<slug>.matrix.md`
One table rendered from `obligations.json`, one row per obligation:

| Obligation | Clause | Example · entry point · layer | Kind / technique | Action | Test | U | P | S | N | Determinism (seed · clock · fault) | Risk | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|

After the table:
- **per-technique coverage**: covered items / identified items, as a %;
- the open questions;
- the channel inventory.
