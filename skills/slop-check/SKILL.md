---
name: slop-check
description: Run arbiter's slop checks directly on files or a directory - deslop-please structural lints (module cycles, tangles, field leaks, shallow modules, sleeps in tests) for Python and TS/JS, and the unslop-anything detector for generated-looking UI, copy and accessibility defaults in TS/JS - and show a proposed fix for the top findings as a diff, without editing. No review, no refactor run. Use for 'slop check', 'deslop this', 'unslop this', 'is this code sloppy', or to try the slop tools out.
argument-hint: "[PATH...]"
---

# slop-check

1. From the repository root run `arbiter slop $ARGUMENTS`. If the shell says `arbiter: command not found`, report
   "arbiter is not installed: run `make install` in the arbiter checkout" and stop. Exit 0 clean, 1 findings,
   2 error (print the stderr line and stop).
2. Relay the output verbatim: one `path:line  severity  tool/rule  message` line per finding with its `proposal:`
   line, the `not run:` notes and the count.
3. Proposals. Take up to 3 findings, most severe first, at most one per rule. For each:
   - read the code around `path:line` (and, for deslop, the places its message names);
   - show the change you would make as a ` ```diff ` block with `---`/`+++` headers, plus one line on why.
   - deslop findings follow `rulebook/deslop.md` in the arbiter checkout: fix from the layer and the type's
     responsibility; no re-exports, forwarding wrappers or getters that only hide the finding.
4. Do not edit any file. Close with "say which proposals to apply". Apply only the ones the user names, then rerun
   step 1 on the same paths and report the count before and after.
