---
name: research
description: Research one ledger topic end to end for arbiter - gather keyed primary sources, run every example, map the technique onto each SDLC stage and onto arbiter's review (agents, gates, skills), draft ledger proposals, and build a self-contained HTML lessons deck from real output. Use for "/research T-NN", "research <topic>", or when a ledger row is `open` with "research booked". One topic per run; never implements the proposals.
argument-hint: "<ledger id T-NN | topic card path> [--stage gather|prove|map|propose|teach|review]"
---

# research

Turn one booked ledger topic into a research file, runnable evidence, ledger proposals and a lessons deck. The owner
approves; nothing here changes arbiter's code.

Inputs, read first:
- the topic card `references/topics/<id>.md`: questions, starting sources, prior arbiter work, SDLC stages;
- `references/template.md`: the research file's fixed sections and the SDLC x arbiter matrix;
- the ledger row (`uv run arbiter ledger list --status open` or `docs/decisions.jsonl`) and issue #16.

## Stages

Run them in order; each ends with its output on disk.

1. **Gather.** Primary sources first: official docs (Context7 for libraries), the paper (arXiv API for abstracts),
   the tool's README and source. Give each source a key `[<PREFIX>-n]` (prefix on the card) and record how deeply it
   was read: `full`, `abstract`, `README`, `docs page`, `second-hand`. A claim no source supports is marked
   `[INFERENCE]`. A source that cannot be fetched is listed as `not read` with the error, never paraphrased from memory.
   Output: `research/research-<slug>.md` in the template's shape.
2. **Prove.** Every example the file or deck shows is run here: a test, a solver query, a fuzz run, a mutation run, a
   proof check. Store input and the verbatim output under `research/examples/<slug>/`, with a `README.md` saying the
   command, tool version and date. Tools install into a scratch venv, `npx`, or `~/.cache/arbiter`, never into
   arbiter's dependencies. An example that cannot run is removed, not kept with invented output.
3. **Map.** Fill the template's matrix: for each SDLC stage, what the technique does there and which arbiter or
   devrem part would carry it (agent brief, gate, skill, planner, forge). Name existing coverage with its path; a stage
   it does not apply to says `n/a` and why.
4. **Propose.** Draft ledger rows (`proposed`) in the research file's Proposals section, each citing source keys,
   with the evidence size stated (a measured result, an anecdote, or none). The integrator moves them into
   `docs/decisions.jsonl` and flips the booking row from `open` to `proposed`.
5. **Teach.** `docs/lessons/<slug>.html`, started from `assets/deck.html` (its comment lists the components:
   captioned code boxes, terminal output with exit chips, stats, steps, compare panels, callouts, term lists, chips,
   tables). 12-20 slides in 2-3 lessons for a reader who has never used the technique. Every listing and output
   comes from stage 2's files, written as plain text in `<pre data-lang>` with line marks (`data-hl`, `data-bad`,
   `data-ok`); never hand-highlight. Build and lint with
   `uv run --with pygments --with beautifulsoup4 python skills/research/assets/deck_build.py docs/lessons/<slug>.html`
   (inlines the shared CSS, JetBrains Mono and navigation; highlights with Pygments) until it reports no errors:
   no code line wider than its column, so nothing scrolls sideways; trim long output with `...` lines, never edit it.
   Then look at every slide in a browser at 1440x900 and 390x844 (no overflow, no clipped or empty-looking slides,
   SVG labels inside their boxes, no console errors) and copy the deck to
   `/mnt/c/Users/ThinkPad/Downloads/agent-reports/decks/` (`mkdir -p` it first; vr never prunes that folder).
6. **Review.** One fresh reviewer (a subagent given only the research file, the examples and the deck, not the
   conversation) reports: claims without a key, examples whose output does not match the file, stages of the matrix
   left vague, and anything a newcomer could not follow. Then a decisions check against the topic card and the owner's
   approved choices. Fix or answer every finding. One reviewer, not a panel (ledger T-49 evidence: one reviewer beat a
   five-stage review on recall and time).

## Rules
- Facts over volume: a short file with every claim keyed beats a long survey.
- Numbers are quoted with their source and setting; never round a study's result into a general claim.
- Keep the owner's vocabulary: the topic names in issue #16.
- Shared files (`docs/decisions.jsonl`, `docs/sources.md`, `docs/decisions.header.md`, `docs/lessons/index.html`)
  are edited by the integrator only, once per wave.
