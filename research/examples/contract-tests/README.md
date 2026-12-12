# Contract-test examples (T-54)

Run on 2026-12-12, Linux x86_64 (WSL2). Every `*.out` file is the verbatim output of the command in its row; the
commands ran from the example's own directory. Tools were installed only into scratch locations: a uv venv at
`/tmp/contract-tests-venv`, `npm i` in `/tmp/ct-pactjs` and `/tmp/ct-gql`, and `GOBIN=/tmp/ct-bin go install`.
Nothing was added to arbiter's dependencies.

All the examples share one break: the users service renames the response field `name` to `full_name` (or
`fullName`), which its own code and tests are happy with, but every consumer that reads `name` breaks. The protobuf and
GraphQL v2 schemas add extra changes on purpose, to show what else the tools report: proto v2 also changes `id` from
`int32` to `string`; GraphQL v2 also adds a required `region: String!` argument and the enum value `Status.BANNED`.
The event example renames `amount_cents` to a decimal string `amount`.
The fix is the same everywhere too: **expand, then contract**: add the new field, keep the old one (deprecated)
until no consumer reads it.

| Example | File(s) | Command | Tool and version | What the output shows |
|---|---|---|---|---|
| Consumer-driven contract, HTTP, Python | `py-pact/test_consumer.py`, `client.py` | `PACT_DO_NOT_TRACK=true python -m pytest -v -p no:cacheprovider -c /dev/null --rootdir . test_consumer.py test_consumer_event.py` → `consumer.out` | pact-python 4.2.0 (pact_ffi 0.5.13, Pact spec V4), pytest 9.2.0, Python 3.13.15 | Both consumer tests pass against Pact's mock server and write `pacts/billing-users.json` and `pacts/analytics-orders.json`: the contract is only what billing and analytics read. |
| Provider verification, HTTP | `py-pact/provider.py`, `verify_provider.py` | `python verify_provider.py v1` / `v2` / `v3` → `verify-v1.out` … `verify-v3.out` | same | v1 passes. v2 (rename) fails: `$ -> Actual map is missing the following keys: name`, exit 1. v3 (adds `full_name`, keeps `name`) passes. |
| Provider verification, event payload | `py-pact/analytics.py`, `test_consumer_event.py`, `verify_event.py` | `python verify_event.py v1` / `v2` → `verify-event-v1.out`, `verify-event-v2.out` | same | The `order.paid` message pact passes for v1 and fails for v2 (`amount_cents` replaced by a decimal string `amount`): `Actual map is missing the following keys: amount_cents`, exit 1. |
| Consumer-driven contract, TypeScript consumer, Python provider | `ts-pact/client.ts`, `client.pact.test.ts` | `PACT_DO_NOT_TRACK=true node --test client.pact.test.ts` → `consumer.out`; then `python ../py-pact/verify_provider.py v2 pacts/web-users.json` (and `v3`) → `verify-v2.out`, `verify-v3.out` | @pact-foundation/pact 17.1.4 (native core 0.5.8), Node 24.19.0 (type stripping, no build step) | A pact written by a TypeScript test is verified by the Python verifier: the pact file is language-neutral. v2 fails on the missing `name`, v3 passes. |
| Schema diff, OpenAPI | `openapi-oasdiff/users-v1.yaml` … `users-v3.yaml` | `oasdiff breaking users-v1.yaml users-v2.yaml --fail-on ERR --color never` (and `users-v3.yaml`) → `breaking-v2.out`, `breaking-v3.out` | oasdiff 1.43.0 (`go install github.com/oasdiff/oasdiff@v1.43.0`, Go 1.26.5) | v2: `error [response-required-property-removed] … removed the required property name from the response with the 200 status`, exit 1. v3: `No breaking changes to report`, exit 0. No server runs: this is a static diff of two specs. |
| Schema diff, Protobuf | `proto-buf/v1`, `v2`, `v2-wire`, `v3` | `buf breaking v2 --against v1`; `buf breaking v2-wire --against v1` (same schema, `breaking.use: [WIRE]`) → `breaking-v2.out`; `buf breaking v3 --against v1` → `breaking-v3.out` | buf 1.76.0 (`go install github.com/bufbuild/buf/cmd/buf@v1.76.0`) | Default category (`FILE`) reports three breaks: the `int32→string` type change on tag 1, and the rename of field 2 (generated code and `json_name`). With `WIRE` only the type change is reported: the rename keeps tag and type, so binary readers survive it but JSON and generated code do not. v3 (new tag 3, old field deprecated) passes, exit 0. |
| Schema diff, GraphQL | `graphql-inspector/schema-v1.graphql` … `schema-v3.graphql` | `graphql-inspector diff schema-v1.graphql schema-v2.graphql` (and `schema-v3.graphql`) → `diff-v2.out`, `diff-v3.out` | @graphql-inspector/cli 8.0.1, graphql 16.15.0 | v2: two breaking changes (required argument `region: String!` added, `User.name` removed) and one dangerous one (enum value `Status.BANNED` added, which exhaustive client switches may not handle), exit 1. v3 (optional argument, `name` deprecated, enum unchanged): `No breaking changes detected`, exit 0. |
| Deck exercise, Protobuf event | `exercise-buf/v1`, `v2`, `v2-wire`, `v3` (`order.proto`) | `buf breaking v2 --against v1`; `buf breaking v2-wire --against v1` (`breaking.use: [WIRE]`); `buf breaking v3 --against v1` → `breaking.out` | buf 1.76.0 | v2 reuses tag 2 for `string amount`: three breaks (type `int64→string`, name, `json_name`), exit 100; under `WIRE` the type change alone still fails, exit 100. v3 keeps tag 2 deprecated and adds `amount` on tag 3: exit 0. |

To rerun the TypeScript example, link a `node_modules` that has `@pact-foundation/pact@17.1.4` into `ts-pact/`
(it is not committed). The Python provider binds port 0 (any free port) because a fixed port was taken on the host.
