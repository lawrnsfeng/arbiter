# Contract tests: which interface changes break consumers, which tools catch them, and what review should require

Date: 2026-12-12. Keys: `[CT-n]`. Ledger: T-54. Issue: #16.

## 1. Scope and reading depth

The topic card asks three questions: what consumer-driven contracts, provider verification and schema contracts
(OpenAPI, protobuf, JSON Schema, GraphQL) are; which interface changes break consumers and which tools detect them in
CI; and what review should require when a diff changes a public API or an event payload.

What was read, and how deeply (full list with URLs in §9):

- **Pattern sources.** Fowler's "Contract Test" `[CT-1]`: full. Robinson's "Consumer-Driven Contracts" `[CT-2]`: full
  read of the schema-versioning, breaking-change, contract and liabilities sections; the XML examples were skimmed.
  Hyrum's Law `[CT-17]`: full.
- **Tool documentation.** Pact: introduction `[CT-3]`, "When to use Pact" `[CT-4]`, can-i-deploy `[CT-5]` and pending
  pacts `[CT-6]`, each a full docs page. pact-python: its MIGRATION.md, v3 release post and consumer guide, through
  Context7 `[CT-7]` (docs pages); the installed 4.2.0 source was read where the docs were silent. Pact JS: community
  snippets through Context7 `[CT-8]` (second-hand; the API was confirmed by running it). Spring Cloud Contract
  introduction `[CT-9]`: docs page. buf breaking overview `[CT-10]`: docs page. Protobuf language guide, "Updating A
  Message Type" `[CT-11]`: that section in full. oasdiff README `[CT-12]` and "How oasdiff decides what is breaking"
  `[CT-13]`: full. graphql-inspector README `[CT-14]`. Google AIP-180 `[CT-15]`: read up to "Serializing defaults"
  (300 of 335 lines). Confluent schema evolution `[CT-16]`: the first 300 of 1,957 lines (compatibility types,
  transitive mode, upgrade order). Schemathesis README `[CT-18]`. cargo-semver-checks README `[CT-19]`: Quick Start and
  FAQ. griffe "Checking" guide `[CT-20]`: the command-line part. huma OpenAPI export `[CT-31]`: docs page through
  Context7.
- **Studies.** arXiv abstracts, fetched through the arXiv API on 2026-12-12: `[CT-21]` to `[CT-26]`. Schwarz et al.
  `[CT-27]`: the abstract only, through Crossref; the publisher page is **not read** (HTTP 403, bot protection). The
  Gothenburg repository-mining study `[CT-29]`: the abstract only, from the page's meta description; the full text is
  **not read** (blocked by an Anubis bot check). eBay's case study `[CT-28]`: full. Raemaekers et al. `[CT-30]`:
  **second-hand**, through `research/research-axes.md` (S24) and the replication abstract `[CT-21]`.
- **Repositories (local).** arbiter: `skills/arbiter-review/references/agents/A5.md`, `A8.md`, `evidence.md`,
  `arbiter/triggers.py`, `arbiter/pipeline.py` (`CONTRACT_PASS`), the per-language `cookbook.md` "API break" rows,
  `skills/e2e-design`. devrem: `agents/architect.md`, `agents/test-engineer.md`, `agents/reviewer.md`,
  `skills/forge/SKILL.md`, `skills/planner/references/issue-template.md`. remembrance: `pkg/rem/openapi.go`.

No full paper was read. Every study number below is from an abstract and is quoted with that abstract's setting.

## 2. What it is

**A contract** is what two programs agree on at the point where they meet: request and response shapes, field names
and types, status codes, event payloads. Pact defines contract testing as "a technique for testing an integration point
by checking each application in isolation to ensure the messages it sends or receives conform to a shared
understanding that is documented in a 'contract'" `[CT-3]`. Fowler's original reason is test doubles: your fast tests
run against a fake of the other service, and a contract test checks that the fake still answers like the real one
`[CT-1]`.

There are two families. They answer different questions.

1. **Schema contracts (provider-authored).** The provider publishes a schema: OpenAPI for HTTP, `.proto` for gRPC
   and Protobuf messages, a GraphQL SDL, JSON Schema or Avro for events. A diff tool compares the old schema with the
   new one and lists the changes that break old clients. oasdiff calls a change breaking "if a consumer that followed
   the old contract can stop working under the new one" `[CT-13]`. It needs no running server, and it covers
   *everything* the schema declares, whether or not anyone uses it.
2. **Consumer-driven contracts (CDC).** Each consumer writes a test against a mock of the provider. The test records
   the requests it sends and the parts of the responses it reads, and that record is the contract (a "pact" file).
   The provider then replays every consumer's pact against its real code: this is **provider verification**. Robinson
   named the pattern in 2006: providers should satisfy "the union of their consumers' contracts" `[CT-2]`. Pact calls
   it "contract by example": "only parts of the communication that are actually used by the consumer(s) get tested",
   so "any provider behaviour not used by current consumers is free to change without breaking tests" `[CT-3]`.

**What it needs.** A schema diff needs the old and new schema files and a tool, and it runs in seconds. CDC needs a
test on the consumer side, a way to start the provider with known data ("provider states"), and a way to move pact
files between teams. Pact's own guide lists where it fits: both sides under your control and under active
development, the provider able to control its data, and few enough consumers that each one can be known `[CT-4]`.

**What it cannot see.**
- Neither family checks business logic. Pact is "about checking the contents and format of requests and responses",
  not "functional testing of the provider" `[CT-4]`. Spring Cloud Contract says the same: "Contract tests are used to
  test contracts between applications, not to simulate full behavior" `[CT-9]`.
- Schema diffs see only what the schema says. A changed default, a changed value format (IPv4 to IPv6) or a change in
  how defaults are serialized are breaking under AIP-180 `[CT-15]`, but the schema can stay identical.
- CDC sees only consumers that wrote a pact. Pact is a poor fit for public APIs whose consumers "cannot be individually
  identified" `[CT-4]`.

**The running example** (`research/examples/contract-tests/`). A users service renames the response field `name` to
`full_name`. Its own code and tests are fine with that, but a billing service and a web front end both read `name`.

- **CDC, Python.** Billing's consumer test produces `pacts/billing-users.json`. Provider verification passes on v1,
  fails on v2 with `$ -> Actual map is missing the following keys: name`, and passes on v3, which adds `full_name` and
  keeps `name` (`py-pact/verify-v*.out`).
- **CDC, across languages.** A TypeScript consumer test (Pact JS 17.1.4, run with `node --test`) writes a pact that the
  Python verifier replays against the same provider, with the same result (`ts-pact/`). The pact file does not care
  which language wrote it.
- **CDC, event payload.** The same works for an event: the `order.paid` message pact fails when `amount_cents`
  becomes a decimal string `amount` (`py-pact/verify-event-v2.out`).
- **Schema diffs.** The same rename seen by three diff tools, each with no server running: oasdiff reports
  `response-required-property-removed` (`openapi-oasdiff/`). `buf breaking` reports the rename of field 2 and, as a
  second, separate change planted on purpose, `id` going from `int32` to `string` (`proto-buf/`). graphql-inspector
  reports `Object field User.name was removed`, plus two planted extras: a required `region: String!` argument and a
  new enum value `Status.BANNED` (`graphql-inspector/`). Each tool passes the v3 "expand, then contract" version.
  JSON Schema has no example here; its compatibility rules are covered only through Confluent's docs `[CT-16]` (F5).

**Words used below.** arbiter's review agents have ids. **A5** looks for broken contracts, data formats and
portability, and **A8** for config and deploy-order problems. A finding must carry evidence, ranked in
`skills/arbiter-review/references/evidence.md`. **E1** is the output of a static tool (compiler, type checker, linter,
or a schema diff here) on the cited line. **E4** is a reproduction test that fails on the change and passes on a fix.
**E9** is an integration or end-to-end run across a boundary. **`hier`** is arbiter's mode that splits a Python diff
into small units and adds one PR-level "contract pass" over the callers of changed signatures (`README.md`).

## 3. Findings

**F1. Breaking changes are common, but each one reaches only part of the consumers.**
- In Maven Central, Raemaekers et al. reported that about one third of library releases introduce a breaking change,
  minor releases included (`[CT-30]`, second-hand). A replication over 119,879 library upgrades and 293,817 clients
  found that "83.4% of these upgrades do comply with semantic versioning", that "most BCs affect code that is not used
  by any client", and that "only 7.9% of all clients are affected" `[CT-21]`.
- In npm, "around 12% of the dependent packages and 14% of their releases were impacted by a breaking change during
  updates of non-major releases", and 44% of the breaking changes that reached clients came in minor and patch
  releases `[CT-22]`.
- In Go (124K libraries, 532K clients), 86.3% of upgrades follow SemVer, "28.6% of no-major upgrades introduce
  breaking changes", and 33.3% of clients "may be affected" `[CT-23]`.

Those are library APIs, not wire APIs. The shared lesson is that "is this change breaking?" and "does it break *a
consumer we have*?" are different questions with different answers. This is the split between schema diffs (§2,
family 1) and CDC (family 2) `[CT-3]`.

**F2. Detection is good for syntax and weak for behaviour.** A 2026 review of 97 primary studies across Maven, npm,
Python, Web APIs and Linux distributions found "43 detection approaches that reach high accuracy on syntactic breaks
but limited coverage on behavioral ones", and names "behavioral break detection at scale" and "the failure of semantic
versioning as a trust mechanism" as open problems `[CT-25]`. Hyrum's Law gives the reason: "with a sufficient number of
users of an API … all observable behaviors of your system will be depended on by somebody" `[CT-17]`. AIP-180 accepts
this: code "will often depend on API behavior and semantics, *even when such behavior is not explicitly supported or
documented*", so visible behaviour must not change in ways likely to break reasonable code `[CT-15]`. Tools catch the
syntax. A CDC test catches the behaviour only for the examples a consumer recorded. Everything else is left to judgment.

**F3. "Breaking" has layers, and the tools let you say which layer you promise.** AIP-180 separates *source*
compatibility (old code still compiles), *wire* compatibility (old clients still talk to new servers) and *semantic*
compatibility (old code still gets what a reasonable developer expects) `[CT-15]`. `buf breaking` turns the first two
into categories, from strictest to loosest: `FILE`, `PACKAGE`, `WIRE_JSON`, `WIRE` `[CT-10]`.

The example shows why the category matters. Renaming field 2 from `name` to `full_name` with the same tag and type
breaks under `FILE`, which `buf breaking` uses when `buf.yaml` sets no `breaking.use` (as in the example) `[CT-10]`:
the generated code changes, and so does `json_name`. Under `WIRE` it passes,
and only the `int32→string` type change on tag 1 is reported (`proto-buf/breaking-v2.out`). That matches the protobuf
guide: changing a field number is "not safe", while removing a field is "safe" as long as its number is never reused.
Reuse "can lead to … Leaked PII/SPII [and] Data corruption" `[CT-11]`. The protobuf guide also warns that a wire-safe
change can still break application code: adding an enum value is "a compilation break for any code with an exhaustive
switch on that enum" `[CT-11]`. graphql-inspector marks exactly that case as *dangerous* rather than *breaking*
(`Enum value Status.BANNED was added`, `graphql-inspector/diff-v2.out`) `[CT-14]`.

**F4. A short list of changes breaks consumers.** Sources agree on the list. The list per source:

| Change | Breaks | Source |
|---|---|---|
| Remove or rename a field, method, endpoint or enum value | Every consumer that used it; a rename is "remove and add" | `[CT-15]` `[CT-12]` `[CT-14]`; example: all five |
| Add a required request field or argument | Old requests become invalid, even if the server would still accept them or there is a default | `[CT-13]` `[CT-15]`; example: `region: String!` |
| Change a field's type (even a wire-compatible one) | Generated code, and wire readers when the wire type changes | `[CT-15]` `[CT-11]` `[CT-10]` |
| Reuse or renumber a protobuf field number | Silent misparsing, data corruption | `[CT-11]` |
| Change a default value, a value format, or how defaults are serialized | Consumers relying on the old behaviour; invisible to schema diffs | `[CT-15]` |
| Tighten validation (shorter max length, narrower resource-name pattern) | Requests that used to succeed | `[CT-15]` |
| Add an enum value to a response | Exhaustive switches in clients (dangerous, not always breaking) | `[CT-15]` `[CT-11]` `[CT-14]` |
| Stop populating a field the server used to fill | Consumers that read it | `[CT-15]` |

**F5. Events have the same problem, plus an upgrade order.** For message streams, the compatibility mode decides who
must upgrade first. Under `BACKWARD` (Confluent Schema Registry's default) you "upgrade all consumers before you start
producing new events". Under `FORWARD` you upgrade producers first. Under `FULL` the two sides "can upgrade …
independently" `[CT-16]`. Non-transitive modes check only against the previous schema. Transitive modes check every
earlier version, and changes can be "incrementally compatible, but not transitively so" `[CT-16]`. JSON Schema's rules
also depend on the content model: with `additionalProperties: false`, even adding an optional field is not forward
compatible `[CT-16]`. Pact covers events with message pacts, which test the payload and leave out the broker. eBay
notes the cost: there "could be a gap between the actual handler expected parameter data types and the mocked message
data types" `[CT-28]`. The example's event pact failed on the renamed field as expected
(`py-pact/verify-event-v2.out`).

**F6. CDC is a workflow, not only a test.** Its value comes from the broker and the release gate.
- `can-i-deploy` checks the "Pact Matrix" of verified consumer and provider versions against what is recorded as
  deployed in an environment, and exits 0 or 1 `[CT-5]`.
- "Pending pacts" let a consumer publish expectations the provider does not meet yet without breaking the provider's
  build. After the first successful verification, a later failure "can only be because the provider has made a
  backwards incompatible change" `[CT-6]`.
- Robinson's liabilities still hold. CDC only works in a "closed community of well-know services". It adds protocol
  overhead. And "a breaking change is still a breaking change": the pattern shows the coupling but does not remove it
  `[CT-2]`.
- Fowler suggests that a contract-test failure against a *third-party* service need not break the build. It should
  start a conversation, and it can run "once a day" on the rhythm of the other service's changes `[CT-1]`.

**F7. Evidence that CDC helps is thin and qualitative.**
- A systematic review with an action-research study concludes that CDC "can ensure syntactic interoperability between
  microservices" and that introducing it "can promote the design and development of higher-quality APIs and code"
  `[CT-27]`. No effect size appears in the abstract.
- A repository-mining study of four open-source systems with 22 microservices found that "using CDC tests seems to
  minimize the number of system tests" `[CT-29]`.
- eBay's notification platform moved from Spring Cloud Contract to Pact because a broker beats a manually maintained
  shared contract repository "in cross-team collaboration scenarios". eBay reports no defect numbers `[CT-28]`.
- Interviews with 17 practitioners in 11 companies name "change impact analysis efforts, ineffective communication of
  changes, and consumer reliance on outdated versions" as the main microservice API-evolution challenges `[CT-24]`.
- A study of how 2,224 OpenAPI specs of 1,368 APIs follow the deprecate-then-remove protocol reports "several severe
  deprecation-related problems" `[CT-26]`.

This search found no controlled study of how many defects contract tests find. Arbiter should treat them as cheap,
precise evidence for syntactic breaks, not as proof of compatibility `[INFERENCE]`.

**F8. The fix is "expand, then contract".** AIP-180: a service "may add the new component, but must not remove the
existing one" within a major version `[CT-15]`. In the example, v3 of each schema adds the new name and keeps the old
one deprecated, and every tool passes it. CDC then says *when* the old field can go: when no verified, deployed
consumer pact reads it `[CT-5]` `[CT-6]`. Removing it earlier is a guess `[INFERENCE]`.

## 4. Tools and current practice

GitHub metadata (stars, last release, licence) was read with `gh api` on 2026-12-12, not from the docs pages in §1.

| Tool | Languages | What it does | Maturity (stars, last release, owner) | Key |
|---|---|---|---|---|
| Pact (pact-python, pact-js, pact-go; Rust core `pact-reference`) | Python, TS/JS, Go, Rust core | CDC for HTTP and messages; mock server for consumer tests; provider verifier; Broker with `can-i-deploy`, pending and WIP pacts | pact-python 689★, 4.2.0 on PyPI 2026-10-23, MIT; pact-js 1,828★, v17.1.4 2026-09-07; pact-go 962★, v2.9.1 2026-11-17; Pact Foundation | `[CT-3]`…`[CT-8]` |
| Spring Cloud Contract | JVM (others through Docker) | Provider- or consumer-driven contracts in a Groovy/YAML DSL; generates provider tests and WireMock stubs | 726★, v5.0.3 2026-06-11; Spring/Broadcom | `[CT-9]` `[CT-28]` |
| oasdiff | Any (OpenAPI 3.0/3.1/3.2 specs) | `breaking` / `changelog` between two specs or git revisions; fails CI on errors; version-bump check; pre-commit hook | 1,507★, v1.43.0 2026-12-10, Apache-2.0 | `[CT-12]` `[CT-13]` |
| buf breaking | Any (Protobuf) | Diffs a schema against git, BSR or an image; `FILE`/`PACKAGE`/`WIRE_JSON`/`WIRE` categories; GitHub Action | buf 11,564★, v1.76.0 2026-12-03, Apache-2.0 | `[CT-10]` |
| graphql-inspector | Any (GraphQL SDL) | Diff marks changes breaking, dangerous or safe; validates operations against a schema; schema coverage | 1,778★, released 2026-12-10, MIT; The Guild | `[CT-14]` |
| Confluent Schema Registry | Avro, Protobuf, JSON Schema events | Rejects a schema version that breaks the subject's compatibility mode at registration | docs page only | `[CT-16]` |
| Schemathesis | Any (OpenAPI, GraphQL, gRPC) | Provider-side conformance: generates requests from the schema and flags responses that violate it ("schema violations") | 3,887★, v4.35.3 2026-12-09, MIT | `[CT-18]` |
| griffe check | Python | Library-API diff against a git ref or PyPI version (removed or moved parameters, changed defaults, changed return types) | 712★, 2.4.1 2026-10-22, ISC | `[CT-20]` |
| cargo-semver-checks | Rust | Library-API semver lints against a baseline version or rev; aims for no false positives; "will not" catch every violation | 1,714★, v0.52.0 2026-12-02, Apache-2.0 | `[CT-19]` |

Library-API checkers for Go (`apidiff`, `gorelease`) and TypeScript (`api-extractor`) are already in arbiter's
cookbooks. They were not re-read for this topic. The TypeScript row is marked `†` (from memory) in
`skills/ts-review/references/cookbook.md`.

**Current practice in the sources.**
- Run the schema diff in CI or as a pre-commit hook, against the main branch or the last release `[CT-10]` `[CT-12]`.
- Run CDC with a broker, `can-i-deploy` before every deploy and `record-deployment` after it `[CT-5]`.
- Enable pending pacts on provider builds `[CT-6]`.
- Keep consumer assertions loose: match types rather than values, and follow the robustness principle `[CT-28]`
  `[CT-2]`.

## 5. SDLC map

| Stage | What the technique does here | Carried by (arbiter / devrem part, or proposed) | Existing coverage (path) |
|---|---|---|---|
| Plan / spec | State the contract as an artifact (routes, fields, types, optionality, status codes) and the compatibility promise: which layer (`FILE`/`WIRE`), how long a deprecated field lives, and who upgrades first for events `[CT-10]` `[CT-15]` `[CT-16]`. | devrem planner (`## Contract` in the issue); forge architect (Contract section quoted from Go code). Proposed: the Contract section also names the compatibility layer and the deprecation window. | `~/relic/devrem/skills/planner/references/issue-template.md` (`## Contract`, "Contract (assumed)"); `~/relic/devrem/skills/forge/SKILL.md` boundary row and step 3 (frozen contract, both lanes); `~/relic/devrem/agents/architect.md` (Contract as a `huma.Register` diff). |
| Design review | Check the frozen contract against the generated schema: a spec says `full_name`, the code still says `name`. This is a contract-shaped case of spec drift. | EGM-style fresh review (T-49 decisions-aware review, T-50 spec drift). Proposed: compare the issue's Contract with the head's generated OpenAPI. | T-49, T-50 rows in `docs/decisions.jsonl` (proposed); no tool today. |
| Implement | The consumer writes its client against a mock that the contract keeps honest. The provider runs verification or a schema diff locally before pushing. | devrem test-engineer (mock-server client tests in remedy; "a contract test when a fake stands in for a real store" in remembrance); e2e-design `--layers` assigns "a client against its API contract → the contract-like layer". | `~/relic/devrem/agents/test-engineer.md` §1; `skills/e2e-design/SKILL.md` step 0 (layers); `skills/e2e-design/references/unhappy.md` ("Fakes encode *your belief* … Pair them with contract tests"). |
| Code review | When a diff touches a schema or a public surface: run the schema diff between base and head as E1 evidence, and replay any pact files in the repo as E4/E9 evidence. Require one of them for a changed interface. Grade a break by its real consumers (F1). | arbiter A5 (checklist items 1, 3 and 6); `triggers.A5_PATH` (fires on `openapi`, `.proto`, `.graphql`, `schema/`); the `hier` CONTRACT pass (`pipeline.CONTRACT_PASS`) for in-repo callers; proof agent P for replay. Proposed: schema-diff tools in A5's E1 hints and the cookbooks, and a gate that runs them (§7). | `skills/arbiter-review/references/agents/A5.md` (E1 lists only library-API tools); `arbiter/triggers.py` `A5_PATH`, `A5_PUBLIC`; `arbiter/pipeline.py` `CONTRACT_PASS`; cookbooks' "API break" rows (`skills/*-review/references/cookbook.md`); `research/research-axes.md` axis 9 (buf breaking, oasdiff marked from memory). |
| Test | Contract tests are a test layer between unit and e2e: they replace "deploy the world" e2e checks of message format, not functional tests `[CT-4]` `[CT-9]` `[CT-28]`. e2e-judge can count a contract test as covering a boundary obligation's format half, never its behaviour half `[INFERENCE]`. | e2e-design / e2e-judge (obligations per layer); devrem test-engineer. | `skills/e2e-design/references/current-practice.md` (lines on "Keep the fakes honest with contract tests" and Pact V4 / Drift); `skills/e2e-design/references/obligations.md` (layers). |
| Release | Gate the deploy on compatibility: `can-i-deploy` against the target environment `[CT-5]`; a major version bump when the diff is breaking (oasdiff's version check `[CT-12]`, cargo-semver-checks `[CT-19]`); the right upgrade order for events `[CT-16]`; keep the old field until every deployed consumer has moved (F8). | arbiter A5 item 6 (semver) and A8 item 4 (deploy order); devrem forge integration train ("runs remedy against the real backend branch"). | `skills/arbiter-review/references/agents/A5.md` item 6; `skills/arbiter-review/references/agents/A8.md` item 4; `~/relic/devrem/skills/forge/SKILL.md` step 3 (integration train). |
| Operate | A schema registry rejects an incompatible event schema at publish time `[CT-16]`. Schemathesis checks a running staging API against its schema `[CT-18]`. Deprecation and sunset signals tell consumers what will go `[CT-26]`. Traffic tells you which fields real consumers read (Hyrum) `[CT-17]` `[INFERENCE]`. | Not arbiter (review-time only). Runtime traces are T-61's topic. | n/a for arbiter today: arbiter has no runtime inputs. |

## 6. Relation to the other booked topics

- **T-49 / T-50 (decisions-aware review, spec drift).** A frozen `## Contract` in a devrem issue is a decision.
  Checking the diff's generated schema against it is the most mechanical case of both topics. This topic supplies the
  tools (oasdiff, buf, graphql-inspector), and T-49/T-50 supply the "which decision" lookup.
- **T-51 (golden/snapshot tests).** A recorded provider response is a golden file. A contract test is what keeps that
  golden honest when the provider changes (Fowler's point about doubles `[CT-1]`). The two complement each other.
- **T-52 (property-based) and T-53 (fuzzing).** Schemathesis is property-based testing over an OpenAPI schema
  `[CT-18]`. It is the provider-conformance half that CDC lacks: Pact's docs say provider contract testing alone does
  not show that "the provider can meet all its consumers' expectations" `[CT-3]`. This is an overlap; it should be
  owned once.
- **T-55 (mutation testing).** A pact with loose matchers can pass a provider that returns the wrong value of the
  right type. Mutants of response values would measure that gap `[INFERENCE]`.
- **T-56 / T-57 (TLA+, z3).** Robinson counts *conversations* as part of the contract: multi-step exchanges where the
  provider must remember state `[CT-2]`. Those are state machines. The state gate models them inside one repo. Pact's
  provider states only set them up, without checking the sequence `[INFERENCE]`.
- **T-59 (assertions in code).** The robustness principle and "just enough validation" on the receiving side `[CT-2]`
  `[CT-28]` are runtime contract checks at a trust boundary. They overlap with T-59's runtime invariants.
- **T-61 / T-62 (traces, metrics).** Field-level usage from production traffic is how to tell whether a "breaking"
  removal touches a real consumer (F1, Hyrum `[CT-17]`). This depends on T-61.
- **T-63 / T-64 (feature flags, canaries).** Expand-then-contract is a rollout pattern. A canary catches what a
  contract test missed (semantic breaks, F2). Both are later layers of the same defence.
- **T-58 (Lean/Coq) and T-60 (deterministic simulation).** No direct overlap.

## 7. Proposals

Draft ledger rows. Ids are TBD by the integrator.

| id (TBD) | title | status | evidence (keys, size) | where | next |
|---|---|---|---|---|---|
| T-54a | A5 gets schema-diff tools as E1: `oasdiff breaking`, `buf breaking`, `graphql-inspector diff` between base and head when `A5_PATH` fires | proposed | `[CT-10]` `[CT-12]` `[CT-13]` `[CT-14]`; 3 runs in `research/examples/contract-tests/` (each tool flagged the rename and passed the fix); no measured review benefit yet | `skills/arbiter-review/references/agents/A5.md` (proof plan hints, E1); the four `cookbook.md` "API break" rows; `tools.EPHEMERAL` for the binaries | Cheapest experiment: add one seeded case per language to `eval/seeded/` that renames a required OpenAPI/proto field (A5 `api`, must-find) plus one clean "expand" twin. Run arbiter with and without the E1 hint and compare recall and false positives on the pair. |
| T-54b | Gate: run the schema diff as an analyzer in `gates.py` and turn each breaking change on an added line into a verifier-panel candidate (same path as SAST candidates) | proposed | `[CT-12]` (exit code with `--fail-on ERR`, source locations), `[CT-10]` (`file:line:col` output); example outputs show stable machine-readable lines; size: 3 tool runs, no arbiter run | `arbiter/gates.py` (`ToolKind.ANALYZER`), `arbiter/tools.py` (detection by schema files) | Depends on T-54a's seeded cases. Decide by whether the candidate path finds the seeded break when the A5 finder is skipped (ablation), at zero false positives on the clean twin. |
| T-54c | Review rule: a diff that changes a public wire contract (schema file, route or payload struct, event payload) must come with a schema diff that passes, or a contract or consumer test that exercises the changed field, or a stated intended break with a version bump and every in-repo caller migrated. Otherwise it is an A5 `api` finding at `warn`. | proposed | `[CT-15]` (rename = remove + add; add-then-keep), `[CT-4]` (CDC needs known consumers), `[CT-21]` (7.9% of clients affected, so severity follows real consumers); anecdote-level: devrem's reviewer already blocks "a contract mismatch with the backend" | `skills/arbiter-review/references/agents/A5.md` checklist item 3 and "Do not report" list | Cheapest experiment: rerun the last 20 arbiter reviews whose diffs touch `A5_PATH` files and count how often the rule fires and how often the owner agrees (one owner session). |
| T-54d | devrem boundary changes: export remembrance's OpenAPI at base and head and run `oasdiff breaking` in the forge integration train; the frozen `## Contract` names the promised layer and the deprecation window | proposed | `[CT-31]` (huma generates the spec; remembrance serves it at `/openapi.json`, `pkg/rem/openapi.go`); `[CT-12]`; `[CT-5]` for the later broker step; no measurement | `~/relic/devrem/skills/forge/SKILL.md` step 3; `~/relic/devrem/skills/planner/references/issue-template.md` `## Contract`; remembrance `make check` | Cheapest experiment: dump `api.OpenAPI()` from remembrance at two tags with one known payload change, and see whether oasdiff reports exactly that change and nothing else (one afternoon). Only then consider Pact between remedy (Rust) and remembrance (Go). |
| T-54e | e2e-design / e2e-judge: name a "contract" layer; a boundary obligation's message-format half may be covered by a contract test, its behaviour half never | proposed | `[CT-4]` `[CT-9]` `[CT-28]` (contract tests are not functional tests); size: none, design rule | `skills/e2e-design/references/obligations.md`, `skills/e2e-judge` grading | Cheapest experiment: run e2e-judge on one existing suite that has a mock-server client test, and check whether the split changes any obligation's grade. |

## 8. Risks and open questions

- **No study measures defect detection by contract tests.** The evidence is a literature-review theory, a 4-system
  mining study and one company report `[CT-27]` `[CT-29]` `[CT-28]`. T-54a's seeded pair is the first measurement
  arbiter would have.
- **Schema diffs presuppose a schema in the repo.** Code-first services (huma, FastAPI, NestJS) generate theirs. To
  diff them, arbiter would need to build and run code at both base and head inside the sandbox. That is the E4/E9 cost
  class, not E1 `[INFERENCE]`.
- **False "breaking" is a policy question.** oasdiff reports a new required request property as breaking even when the
  server still accepts requests without it `[CT-13]`. A project with a looser promise must say so in config, or the
  rule in T-54c becomes noise. AIP-180 says an API "only called by client code written by the same team" "should
  carefully consider its own compatibility requirements" `[CT-15]`.
- **CDC needs organisation, not just code.** A broker, provider states, and both teams agreeing `[CT-2]` `[CT-4]`. For
  arbiter, which reviews one repo's diff, CDC is evidence only when pact files are already in the repo or reachable
  `[INFERENCE]`.
- **Semantic breaks stay out of reach of every tool here** (F2) `[CT-25]` `[CT-15]`. A changed default or value format
  is left to the A1/A5 finders and the proof agent's replay.
- **Open: TypeScript library APIs.** api-extractor is the cookbook entry, but it is from memory. A verified TS
  library-API diff is still missing. It is a neighbouring topic, not checked here.
- **Open: event schemas without a registry.** For JSON events with no registry, the only checks are a message pact or a
  JSON Schema diff. A JSON Schema diff tool was not evaluated here.

## 9. Sources

| Key | Title | Author / owner | Date | URL | Read |
|---|---|---|---|---|---|
| CT-1 | Contract Test (bliki) | Martin Fowler | 2011-01-12, revised 2018-01-01 | https://martinfowler.com/bliki/ContractTest.html | full |
| CT-2 | Consumer-Driven Contracts: A Service Evolution Pattern | Ian Robinson (martinfowler.com) | 2006-06-12 | https://martinfowler.com/articles/consumerDrivenContracts.html | full (examples skimmed) |
| CT-3 | Pact Docs: Introduction | Pact Foundation | updated 2026-12-02 | https://docs.pact.io/ | docs page |
| CT-4 | Pact Docs: When to use Pact | Pact Foundation | updated 2022-04-13 | https://docs.pact.io/getting_started/what_is_pact_good_for | docs page |
| CT-5 | Pact Docs: Can I Deploy | Pact Foundation | updated 2022-10-05 | https://docs.pact.io/pact_broker/can_i_deploy | docs page |
| CT-6 | Pact Docs: Pending pacts | Pact Foundation | updated 2023-07-24 | https://docs.pact.io/pact_broker/advanced_topics/pending_pacts | docs page |
| CT-7 | pact-python MIGRATION.md, v3 release post, consumer guide (via Context7 `/pact-foundation/pact-python`) | Pact Foundation | 2024–2025 | https://github.com/pact-foundation/pact-python | docs page; 4.2.0 source read for the message envelope |
| CT-8 | Pact JS usage snippets (via Context7 `/websites/pact_io`) | Pact community | n/a | https://docs.pact.io/implementation_guides/javascript | second-hand (confirmed by running) |
| CT-9 | Introducing Spring Cloud Contract (5.0.3) | Spring / Broadcom | 2026 | https://docs.spring.io/spring-cloud-contract/reference/getting-started/introducing-spring-cloud-contract.html | docs page |
| CT-10 | Detecting breaking changes (buf) | Buf Technologies | 2026 | https://buf.build/docs/breaking/ | docs page |
| CT-11 | Language Guide (proto 3): Updating A Message Type | Google / protobuf.dev | 2026 | https://protobuf.dev/programming-guides/proto3/#updating | docs page (section full) |
| CT-12 | oasdiff README | oasdiff | 2026-12 | https://github.com/oasdiff/oasdiff | README |
| CT-13 | How oasdiff Decides What Is Breaking | oasdiff | 2026-12 | https://github.com/oasdiff/oasdiff/blob/main/docs/WHAT-IS-BREAKING.md | full |
| CT-14 | GraphQL Inspector README | The Guild / graphql-hive | 2026-12 | https://github.com/graphql-hive/graphql-inspector | README |
| CT-15 | AIP-180: Backwards compatibility | Google API Improvement Proposals | 2019-07-23 | https://google.aip.dev/180 | docs page (300 of 335 lines) |
| CT-16 | Schema Evolution and Compatibility for Schema Registry | Confluent | 2026 | https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html | docs page (first 300 of 1,957 lines) |
| CT-17 | Hyrum's Law | Hyrum Wright | n/a | https://www.hyrumslaw.com/ | full |
| CT-18 | Schemathesis README | Schemathesis | 2026-12 | https://github.com/schemathesis/schemathesis | README |
| CT-19 | cargo-semver-checks README | Predrag Gruevski (obi1kenobi) | 2026-12 | https://github.com/obi1kenobi/cargo-semver-checks | README (Quick Start, FAQ) |
| CT-20 | Griffe: Checking APIs | Timothée Mazzucotelli | 2026 | https://mkdocstrings.github.io/griffe/guide/users/checking/ | docs page (command line) |
| CT-21 | Breaking Bad? Semantic Versioning and Impact of Breaking Changes in Maven Central | Ochoa, Degueule, Falleri, Vinju | 2021-10 | https://arxiv.org/abs/2110.07889 | abstract |
| CT-22 | I depended on you and you broke me: An empirical study of manifesting breaking changes in client packages | Venturini, Cogo, Polato, Gerosa | 2023-01 | https://arxiv.org/abs/2301.04563 | abstract |
| CT-23 | A Large-Scale Empirical Study on Semantic Versioning in Golang Ecosystem (ASE'23) | Li, Wu, Fu, Zhou | 2023-09 | https://arxiv.org/abs/2309.02894 | abstract |
| CT-24 | Microservice API Evolution in Practice: A Study on Strategies and Challenges | Lercher, Glock, Macho, Pinzger | 2023-11 | https://arxiv.org/abs/2311.08175 | abstract |
| CT-25 | Breaking Changes in Software Ecosystems: A Systematic Literature Review | Chen, Bi, Wang, Thongtanunam | 2026-05 | https://arxiv.org/abs/2605.24397 | abstract |
| CT-26 | A First Look at the Deprecation of RESTful APIs: An Empirical Study | Yasmin, Tian, Yang | 2020-08 | https://arxiv.org/abs/2008.12808 | abstract |
| CT-27 | Ensuring Syntactic Interoperability Using Consumer-Driven Contract Testing (STVR) | Schwarz, Quast, Riehle | 2025-06-19 | https://doi.org/10.1002/stvr.70006 | abstract (Crossref); publisher page not read: HTTP 403 |
| CT-28 | API Evolution Is a Challenge. Could Contract Testing Be the Solution? | Wang, Wang, Huang, Van Couvering, Liu (eBay) | 2023-01-26 | https://innovation.ebayinc.com/stories/api-evolution-with-confidence-a-case-study-of-contract-testing-adoption-at-ebay/ | full |
| CT-29 | Testing in microservice systems: A repository mining study on open-source systems using contract testing | University of Gothenburg (author not shown) | c. 2022 | https://gupea.ub.gu.se/items/800db12a-956b-4343-a499-074f2451414c | abstract (page meta); full text not read: Anubis bot check |
| CT-30 | Semantic versioning and impact of breaking changes in the Maven repository | Raemaekers, van Deursen, Visser | 2017 | https://jstvssr.github.io/assets/pdf/semantic-versioning-maven.pdf | second-hand (`research/research-axes.md` S24; `[CT-21]` abstract) |
| CT-31 | Huma docs: CLI `openapi` command, client SDK tutorial (via Context7 `/danielgtaylor/huma`) | Daniel G. Taylor | 2026 | https://github.com/danielgtaylor/huma | docs page |
