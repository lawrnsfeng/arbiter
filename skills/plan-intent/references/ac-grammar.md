# Acceptance criteria as test paths

Every acceptance criterion is the path of the test that proves it: **feature › rule › case**. The feature is what is
tested, the rule the condition it is tested under, the case the outcome.

| Level | Rust | Go | TypeScript |
|---|---|---|---|
| Feature | module path (+ optional `mod <feature>`) | `Test<Feature>` | file + non-rule `describe` |
| Rule | `mod when_…/with_…/without_…/given_…` | `t.Run("when …")` | `describe('when …')` |
| Case | `fn <outcome>` / `#[case::<outcome>]` | `t.Run("<outcome>")` / table row `name` | `it('<outcome>')` |

## Examples

Rust (`crates/core/src/backup_tests.rs`):
```rust
mod when_retention_is_one {
    use super::*;

    #[test]
    fn keeps_only_the_newest() { /* … */ }
}

// an rstest fn named as a rule: each #[case::…] is one case under it
#[rstest]
#[case::deletes_nothing(0)]
fn when_no_backups_exist(#[case] retention: usize) { /* … */ }
```
Test paths: `core::backup_tests › when_retention_is_one › keeps_only_the_newest` and
`core::backup_tests › when_no_backups_exist › deletes_nothing`.

Go (`internal/backup/sweep_test.go`):
```go
func TestSweep(t *testing.T) {
	t.Run("when retention is 1", func(t *testing.T) {
		t.Run("keeps only the newest", func(t *testing.T) { /* … */ })
	})
	t.Run("given a legacy bucket", func(t *testing.T) {
		for _, tc := range []struct{ name string }{
			{name: "skips legacy backups"},
		} {
			t.Run(tc.name, func(t *testing.T) { /* … */ })
		}
	})
}
```
Test path: `TestSweep › when retention is 1 › keeps only the newest`.

TypeScript (`web/restore.test.ts`):
```ts
describe('when two backups exist', () => {
  it('lists the newest first', () => { /* … */ });
});
```
Test path: `restore › when two backups exist › lists the newest first`.

## Rules
- A case is a present-tense outcome with its value: `keeps only the newest`, `returns 402`. No "should", no ids.
- Go table rows need a literal `name` string, read through `t.Run(tc.name, …)`.
- A rule needs at least one case beneath it: a lone Go `t.Run("when …")` with no subtest inside is read as a case with
  no rule.
- Write an AC as `AC<n> (<layer>; E<k>): <feature> › <rule> › <case>`. Its examples carry the values.
- The AC → test map lives outside the repository (in the plan and what the host files). Test names never carry AC,
  example or obligation ids. Rename an old id-prefixed test when a change touches it.
- Lint the tests a change adds or edits: `arbiter behaviours lint --base <ref>`. List the existing tests:
  `arbiter behaviours list <path>`.
