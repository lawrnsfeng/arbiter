#!/usr/bin/env python3
"""Regression gate for an eval suite in CI: compares a candidate run with a baseline run, case by case.

Stdlib only, Python 3.10+, so any repository can copy it. The input format is `references/gates.md` §1:
one JSON object per line, one line per (case, rep):

    {"case": "refund-window", "rep": 0, "status": "ok", "pass": true, "critical": false}

- `status`: `ok` (graded), `truncated` (graded, counted, reported), `error` (infra: never scored as a fail).
- `pass`: the grade; `null` only when status is `error`.
- `critical` (optional): a zero-tolerance case; it must pass in every rep (pass^k), whatever the averages say.

Commands:
    gate.py compare --baseline B.jsonl --candidate C.jsonl [--block --noise noise.md] [--min-effect 0.0]
                    [--max-error-rate 0.05] [--min-pass-rate R] [--block-new-total-failures] [--report report.md]
    gate.py noise RUN1.jsonl RUN2.jsonl [RUN3.jsonl ...] [--report noise.md]

`compare` reports only by default: it prints the verdict and exits 0 even when a check fails. `--block` makes a
failed check exit 1, and needs `--noise`, a report written earlier by `noise --report`: a gate never blocks before
its noise is measured. With `--noise` and no `--min-effect`, the noise report's suggested value is used.

Exit codes: 0 pass (or report only), 1 regression (with --block), 2 usage error, 3 no verdict (too many infra
errors, no shared cases): fix the plumbing, do not read it as a quality result.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path

Z95 = 1.96
PASS, FAIL, USAGE, NO_VERDICT = 0, 1, 2, 3
SUGGESTED = re.compile(r"^Suggested --min-effect: ([0-9.]+)$", re.M)


@dataclass
class Run:
    """One eval run: per-case grades over its reps, plus the attempts that never produced a grade."""

    path: str
    grades: dict[str, list[bool]] = field(default_factory=dict)
    critical: set[str] = field(default_factory=set)
    errors: int = 0
    truncated: int = 0

    @property
    def attempts(self) -> int:
        return self.errors + sum(len(g) for g in self.grades.values())

    @property
    def error_rate(self) -> float:
        return self.errors / self.attempts if self.attempts else 1.0

    def case_rate(self, case: str) -> float:
        g = self.grades[case]
        return sum(g) / len(g)

    def score(self) -> float:
        """Mean of per-case pass rates: each case weighs the same whatever its rep count (clustered on case)."""
        return statistics.fmean(self.case_rate(c) for c in self.grades) if self.grades else 0.0


def load(path: str) -> Run:
    run = Run(path)
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            case, status = str(row["case"]), row.get("status", "ok")
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            raise SystemExit(f"gate: {path}:{n}: not a result row ({e})") from e
        if row.get("critical"):
            run.critical.add(case)
        if status == "error":
            run.errors += 1
            continue
        if status not in ("ok", "truncated") or not isinstance(row.get("pass"), bool):
            raise SystemExit(f"gate: {path}:{n}: status must be ok|truncated|error and pass a boolean")
        run.truncated += status == "truncated"
        run.grades.setdefault(case, []).append(row["pass"])
    return run


def mean_ci(values: list[float]) -> tuple[float, float]:
    """Mean and 95% half-width from the standard error of the mean; 0 width for fewer than 2 values."""
    m = statistics.fmean(values)
    if len(values) < 2:
        return m, 0.0
    return m, Z95 * statistics.stdev(values) / math.sqrt(len(values))


def pct(x: float) -> str:
    return f"{100 * x:+.1f} pp" if x else "0.0 pp"


def min_effect_from(noise_report: str) -> float:
    m = SUGGESTED.search(Path(noise_report).read_text())
    if not m:
        raise SystemExit(f"gate: {noise_report}: no 'Suggested --min-effect: <x>' line (write it with gate.py noise)")
    return float(m.group(1))


def compare(a: argparse.Namespace) -> int:
    if a.block and not a.noise:
        sys.stderr.write(
            "gate: --block needs --noise <file from gate.py noise>: a gate never blocks before its noise is measured\n"
        )
        return USAGE
    if a.min_effect is None:
        a.min_effect = min_effect_from(a.noise) if a.noise else 0.0
    base, cand = load(a.baseline), load(a.candidate)
    lines = ["## Eval gate" if a.block else "## Gate (report only)", ""]
    verdict, reasons = PASS, []

    for run, name in ((base, "baseline"), (cand, "candidate")):
        if run.error_rate > a.max_error_rate:
            lines.append(
                f"**NO VERDICT**: {name} infra error rate {run.error_rate:.0%} > {a.max_error_rate:.0%} "
                f"({run.errors} of {run.attempts} attempts). Fix the harness; this is not a quality result."
            )
            emit(lines, a.report)
            return NO_VERDICT

    shared = sorted(set(base.grades) & set(cand.grades))
    if not shared:
        lines.append("**NO VERDICT**: baseline and candidate share no graded case.")
        emit(lines, a.report)
        return NO_VERDICT

    diffs = [cand.case_rate(c) - base.case_rate(c) for c in shared]
    d, half = mean_ci(diffs)
    lo, hi = d - half, d + half
    base_s = statistics.fmean(base.case_rate(c) for c in shared)
    cand_s = statistics.fmean(cand.case_rate(c) for c in shared)

    # 1. a confident drop: the whole paired CI is below zero, and the drop is at least --min-effect
    if hi < 0 and -d >= a.min_effect:
        verdict = FAIL
        reasons.append(f"pass rate changed {pct(d)} (95% CI {pct(lo)} to {pct(hi)}), entirely below zero")
    # 2. zero-tolerance cases: pass^k, every rep must pass
    broken = sorted(c for c in cand.critical & set(cand.grades) if not all(cand.grades[c]))
    if broken:
        verdict = FAIL
        reasons.append(f"critical case(s) failed in at least one rep: {', '.join(broken)}")
    # 3. an absolute floor, when the suite has one
    if a.min_pass_rate is not None and cand.score() < a.min_pass_rate:
        verdict = FAIL
        reasons.append(f"candidate pass rate {cand.score():.1%} < floor {a.min_pass_rate:.1%}")
    # 4. cases that went from passing at least once to failing every rep
    lost = [c for c in shared if any(base.grades[c]) and not any(cand.grades[c])]
    if lost and a.block_new_total_failures:
        verdict = FAIL
        reasons.append(f"case(s) now fail in every rep: {', '.join(lost)}")

    inconclusive = verdict == PASS and lo < -max(a.min_effect, 0.0) and hi >= 0
    lines += [
        f"**{'FAIL' if verdict else 'PASS'}**" + (" (a drop is possible but not shown: see the CI)" * inconclusive),
        "",
        "| | baseline | candidate | paired difference (95% CI) |",
        "|---|---|---|---|",
        f"| pass rate, {len(shared)} shared cases | {base_s:.1%} | {cand_s:.1%} | {pct(d)} ({pct(lo)} to {pct(hi)}) |",
        f"| infra errors | {base.errors} | {cand.errors} | |",
        f"| truncated | {base.truncated} | {cand.truncated} | |",
        "",
        f"Noise floor at this size: ±{100 * half:.1f} pp. A smaller real change cannot be told from run-to-run noise.",
    ]
    if only := sorted(set(base.grades) ^ set(cand.grades)):
        lines.append(f"Not compared (in one run only): {', '.join(only)}")
    if reasons:
        lines += ["", "Why it failed:", *[f"- {r}" for r in reasons]]
    if lost and not a.block_new_total_failures:
        lines += ["", f"Now failing in every rep (warning): {', '.join(lost)}"]
    moved = sorted((cand.case_rate(c) - base.case_rate(c), c) for c in shared if cand.grades[c] != base.grades[c])
    if moved:
        lines += ["", "| case | baseline | candidate |", "|---|---|---|"]
        lines += [f"| {c} | {fmt(base.grades[c])} | {fmt(cand.grades[c])} |" for delta, c in moved if delta]
    emit(lines, a.report)
    return verdict if a.block else PASS


def fmt(grades: list[bool]) -> str:
    return f"{sum(grades)}/{len(grades)}"


def noise(a: argparse.Namespace) -> int:
    """Run-to-run spread of the same system: the input to --min-effect and to the case/rep budget."""
    runs = [load(p) for p in a.runs]
    scores = [r.score() for r in runs]
    lines = ["## Eval noise", "", "| run | cases | attempts | errors | pass rate |", "|---|---|---|---|---|"]
    lines += [
        f"| {r.path} | {len(r.grades)} | {r.attempts} | {r.errors} | {s:.1%} |"
        for r, s in zip(runs, scores, strict=True)
    ]
    sd = statistics.stdev(scores) if len(scores) > 1 else 0.0
    common = sorted(set.intersection(*(set(r.grades) for r in runs)))
    flaky = [c for c in common if len({g for r in runs for g in r.grades[c]}) > 1]  # both grades seen somewhere
    lines += [
        "",
        f"Spread of run scores: min {min(scores):.1%}, max {max(scores):.1%}, standard deviation {100 * sd:.1f} pp.",
        f"Suggested --min-effect: {2 * sd:.3f}",
        "(two standard deviations of the run score; pass this file to `compare --noise`).",
        f"Cases whose grade changes between reps or runs ({len(flaky)}): {', '.join(flaky) or 'none'}",
    ]
    emit(lines, a.report)
    return PASS


def emit(lines: list[str], report: str | None) -> None:
    text = "\n".join(lines) + "\n"
    sys.stdout.write(text)
    if report:
        Path(report).write_text(text)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare", help="gate a candidate run against a baseline run")
    c.add_argument("--baseline", required=True)
    c.add_argument("--candidate", required=True)
    c.add_argument("--block", action="store_true", help="exit 1 when a check fails (needs --noise)")
    c.add_argument("--noise", help="report from `gate.py noise --report`; supplies --min-effect when it is not given")
    c.add_argument("--min-effect", type=float, help="ignore confident drops smaller than this (0-1; default 0)")
    c.add_argument("--max-error-rate", type=float, default=0.05, help="above this, no verdict (exit 3)")
    c.add_argument("--min-pass-rate", type=float, help="absolute floor for the candidate (0-1)")
    c.add_argument("--block-new-total-failures", action="store_true", help="fail on cases that now fail every rep")
    c.add_argument("--report", help="also write the markdown report here")
    n = sub.add_parser("noise", help="run-to-run spread of repeated runs of the same system")
    n.add_argument("runs", nargs="+")
    n.add_argument("--report")
    a = p.parse_args(argv)
    if a.cmd == "noise" and len(a.runs) < 2:
        p.error("noise needs at least 2 runs")
    return compare(a) if a.cmd == "compare" else noise(a)


if __name__ == "__main__":
    sys.exit(main())
