---
name: arbiter-setup
description: Create or change your arbiter review preset: asks a few preference questions (speed vs depth, models, strictness, experimental recall switches, slop checks), writes a named preset to ~/.config/arbiter/presets.toml and makes it your default; per-repo overrides go in .arbiter.toml. Use for 'set up arbiter', 'arbiter preset', 'configure review options', or when options are confusing.
argument-hint: "[preset name] [--repo]"
---

# arbiter-setup

arbiter reads every option from one registry (`arbiter options`). A preset is a named set of option values.
Precedence: flag > `ARBITER_*` environment > `--preset NAME` > the repo's `.arbiter.toml` > your default preset >
built-in default. Built-in presets: `balanced` (the defaults), `fast`, `thorough` (`arbiter preset list` shows their
values and yours).

1. Run `arbiter options --json` (every option, its current value and its source) and `arbiter preset list`. If the
   shell says `arbiter: command not found`, report "arbiter is not installed: run `make install` in the arbiter
   checkout" and stop.
2. Ask one form with your harness's question tool (omp `ask`, Claude Code AskUserQuestion). Preselect the current
   values. Questions:
   - **Profile**: fast / balanced / thorough. Recommended: balanced.
   - **Finder model** and **verify model** (text; empty keeps the defaults: omp roles `arbiter-finder` /
     `arbiter-verify`, else Haiku / Sonnet).
   - **Strictness**: `gates` (enforce / report) and `state` (enforce / report / off).
   - **Experimental recall switches** (checkboxes): `base_reads` (T-19), `cochange` (T-04), `sast_candidates`
     (T-01), `diffcov` (T-72). Label each one with its ledger id and "lower precision".
   - **Slop checks**: `deslop` on/off (structural findings new in the PR, on by default), `unslop` on/off (TS/JS UI
     detector and wiring check).
   - **Preset name**: default `mine`, or the name in `$ARGUMENTS`.
   - **Scope**: your default (every repo), or this repo only (default when `$ARGUMENTS` has `--repo`).
3. Write the answers, passing only those that differ from the chosen profile:
   - Your default: `arbiter preset save <name> --default --from <profile> key=value ...`.
   - This repo only: write `.arbiter.toml` at the repo root with `preset = "<profile>"` and an `[options]` table
     holding the differing keys. Never overwrite an existing `.arbiter.toml` without showing its current content in
     the form first.
4. If `deslop` or `unslop` is on, run `arbiter tools install deslop-please` and/or
   `arbiter tools install unslop-anything`. Report a failure verbatim.
5. Print `arbiter options` and one line: "flags and ARBITER_* environment variables still override the preset;
   `--preset NAME` picks another for one run".
6. With no question tool (non-interactive), run `arbiter preset save mine --default --from balanced` and say so.
