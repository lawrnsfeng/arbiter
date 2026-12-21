# deslop-please: structural lints and how to fix them

Shared by the python-refactor skill, the refactorer agent and any Python or TypeScript engineer agent.

## The lints

Run as `deslop-please --lang python --json --ignore wide-directory,long-file` (`--lang typescript` for TS/JS) from
the project root. Exit 0 clean, 1 findings, 2 error. Each diagnostic has `lint`, `key` (a stable symbol, not a line),
`message`, `notes` (`path:line:col: ...` entries) and `file`/`line`.

- **module-cycle**: two or more modules use each other in a circle; the notes name the items that tie them.
- **tangle**: types and the functions that use them know each other in a circle across modules, or more than 7 of
  them do. Moving an impl block or a method does not hide it.
- **field-leak**: code outside a type writes, borrows, indexes or calls a method on one of its fields, directly or
  through a getter or setter. Reading a value is not a leak; only types that guard at least one field and have a real
  method count.
- **shallow-module**: a module with children shows more than 7 functions and at least as many as it hides. Wrappers
  and protocol implementations are not counted.
- **time-in-test**: a test sleeps or reads the real clock (`time.sleep`, `time.monotonic`, `Date.now`,
  `setTimeout`, ...): it guesses at timing the interface does not expose.

`wide-directory` (more than 15 entries) and `long-file` (more than 2,000 lines) are ignored: they are layout
opinions, and arbiter's maintainability facts (MA-03) already measure file length.

## How to fix

- module-cycle: decide which module sits at the lower layer and move the items that tie them there.
- tangle: find the layer each type belongs to; let the higher one call the lower, never both ways.
- field-leak: give the type a method for what callers do with the field and keep the field inside.
- shallow-module: hide the helpers callers do not need behind a few deep functions.
- time-in-test: wait for the event itself or pass a clock the test controls.

deslop's own rules apply to every fix:

- Fix from first principles: ask which layer each module belongs at and what the type is responsible for.
- No mechanical moves that only hide a finding: no re-exports, no forwarding wrappers, no field access moved into a
  getter. Such a move leaves the dependency in place and the lint still sees it.
- Fix every leak of one type in one step, so the type's interface is designed once.
- Draw the module structure before and after the fix (a short list or diagram of who uses whom) in the report.

## Conflicts

A rulebook rule whose `good.py` look-alike matches the code wins over deslop. Ledger the deslop hit as refuted and
name the rule clause that refutes it. Known case: `R45 good.py:37` (`locker.occupied.clear()`, the rule's correct
form) is a deslop field-leak.

## Provenance

[deterministic-machines/deslop-please](https://github.com/deterministic-machines/deslop-please), MIT; the pinned tag
and commit are in `docs/upstream.json` (`arbiter upstream check` reports drift). The lints follow John Ousterhout,
*A Philosophy of Software Design* (deep modules, information hiding). Ledger MA-10, MA-11.
