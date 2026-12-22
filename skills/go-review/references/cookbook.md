# Go command cookbook

`V` = verified in the source column. `†` = from memory. Every command runs in the sandbox from §4.

| Task | Command |
|---|---|
| **Enumerate modules** | `go list -json ./...` V (S26) |
| **Dependency graph** | `go list -deps -test -json ./...` with `Imports`, `Deps`, `TestImports`, `XTestImports` V (S26) |
| **Graph-agnostic** | `codegraph impact <sym> --depth 2 --json`; `codegraph affected <files>`; `codegraph cycles` V (S10) |
| **Single test** | `go test -run '^TestX$' -count=1 ./pkg` † (`-count` V S26) |
| **Property testing** | `rapid.Check(t, func(t *rapid.T){...})` V (S42), run with `-rapid.seed=1 -rapid.nofailfile` so it repeats †. Save the shrunk input as an E4 test `TestArbiterProof<id>`. `testing/quick` (frozen) †. No symbolic checker: translate the condition to z3 by hand and replay its model as a concrete call (E3 snippet or E4 test) |
| **Stateful property** | rapid state machine: `t.Repeat(map[string]func(*rapid.T){"op": ..., "": checkInvariant})`, one entry per operation, `""` runs after every step † |
| **Fuzzing** | `go test -fuzz=FuzzX -fuzztime=60s ./pkg`. Failing input goes to `testdata/fuzz/FuzzX/<hash>` and becomes a regression test. Coverage only on amd64/arm64. Per-input timeout is 1 s. V (S25). Replay a find: `go test -run FuzzX/<hash> ./pkg` |
| **Mutation (test strength)** | Diff-scoped: `gremlins unleash --diff origin/<base>` V (S42). go-mutesting †. E7 needs a non-zero exit on survival, so run each surviving or hand-written patch mutant through a wrapper: `sh -c 'git apply M.patch || exit 2; go test -count=1 ./pkg; s=$?; git apply -R M.patch; [ $s -eq 0 ] && { echo "survived: M.patch"; exit 1; }; exit 0'`. Report only survivors on changed lines, ≤1 per line; skip logging, time and message-string mutants |
| **Golden replay** | `git checkout <base> -- <testdata golden paths>`, run that test without `-update` (`go test -run '^TestX$' ./pkg`): it must fail showing the hidden diff. Then `git checkout HEAD -- <paths>` † |
| **Sanitizer / race** | `go test -race ./pkg`. It finds races **only on executed paths**. Exit code 66. V (S24) |
| **Interleaving replay** | `-race` stays silent on a mutex-protected check-then-act. Force the order instead: `synctest.Test` with a distinct fake `time.Sleep` per goroutine in the counterexample's order, then assert the invariant. A seeded simulation runs twice with the same seed; both runs must print the same trace † |
| **Type checker as oracle** | `go vet` †, `staticcheck ./...` † |
| **SAST** | semgrep (same flags) V. `gosec ./...` †. `govulncheck ./...` † |
| **API break** | `apidiff` (sorts changes into incompatible and compatible) V (S41). `gorelease` (S41 secondary). Schemas (base file from `git show <base>:<path>`): `oasdiff breaking <base-file> <head-file> --fail-on ERR`; `buf breaking --against '.git#ref=<base>'`; `graphql-inspector diff <base-file> <head-file>` † |
| **Benchmark** | `go test -run='^$' -bench=. -count=10 > old.txt`, same for `new.txt`, then `benchstat old.txt new.txt`. Use **≥10 runs, ideally 20.** V (S31) |
| **e2e** | `go test -tags=integration` † |
| Build gate | `go build ./...` |
| Vet gate | `go vet ./...` |
| Lint gate | `golangci-lint run --new-from-rev=<base>` (when `.golangci.*` exists) or `staticcheck ./...` |
| Test gate | `go test -count=1 <pkgs>` |
| Race | `go test -race -count=1 <pkgs>` |
| Analyzers | `gosec -fmt=json ./...`; `govulncheck -json ./...` |
