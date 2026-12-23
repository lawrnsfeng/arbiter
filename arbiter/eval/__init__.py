"""Accuracy eval: seeded corpus, the Martian golden set, SWR-Bench, AACR-Bench and the refactor benchmark."""

import argparse

from ..model import Decompose
from . import aacr, calibrate, martian, refactor, seeded, slopharvest, swr

REVIEW_FROM = "review with the arbiter checkout at DIR (its .venv), for A/B runs"
PR_HELP = "only PRs whose URL ends with this text (owner/repo/pull/N or repo/pull/N); repeatable"
DECIDE = "one capped Opus decision call per review (exports ARBITER_DECIDE)"
JUDGE = "auto (default): Clef first while the free Workers AI allowance lasts, else the LLM judge; sonnet: LLM only"
PASSES = "per-unit finder passes merged by location (exports ARBITER_FINDER_PASSES)"
STATE = "state-machine gate mode for the reviews (exports ARBITER_STATE; default report)"
STATE_MODES = ("enforce", "report", "off")
SPLIT = "only the cases of this split (eval/splits.json)"


def _non_negative(text: str) -> int:
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"expected a non-negative integer, got {text!r}")
    return int(text)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="arbiter eval")
    sub = ap.add_subparsers(dest="suite", required=True)
    s = sub.add_parser("seeded")
    s.add_argument("action", choices=("build", "run"))
    s.add_argument("--lang", help="python,go,rust,ts")
    s.add_argument("--case", help="substring filter on <lang>-<slug>; comma-separated for several")
    s.add_argument("--split", choices=("feedback",), help=SPLIT)
    s.add_argument("--effort", default="standard", choices=("quick", "standard", "deep"))
    s.add_argument("--harness")
    s.add_argument("--model")
    s.add_argument("--verify-model")
    s.add_argument("--decompose", choices=[d.value for d in Decompose], help="review units (exports ARBITER_DECOMPOSE)")
    s.add_argument("--parallel", type=int, default=2, help="cases reviewed at once")
    s.add_argument("--review-from", metavar="DIR", help=REVIEW_FROM)
    s.add_argument("--decide", action="store_const", const="1", help=DECIDE)
    s.add_argument("--state", choices=STATE_MODES, help=STATE)
    m = sub.add_parser("martian")
    m.add_argument("action", choices=("fetch", "run", "golden"))
    m.add_argument(
        "--repo",
        help="golden set: sentry, grafana, cal_dot_com, or one built with `golden` (eval/martian/golden/REPO.json)",
    )
    m.add_argument("--limit", type=int)
    m.add_argument("--offset", type=_non_negative, default=0, help="skip the first N PRs (continue an earlier sample)")
    m.add_argument("--effort", default="standard", choices=("quick", "standard", "deep"))
    m.add_argument("--harness")
    m.add_argument("--model")
    m.add_argument("--verify-model")
    m.add_argument("--decompose", choices=[d.value for d in Decompose], help="review units (exports ARBITER_DECOMPOSE)")
    m.add_argument("--pr", action="append", help=PR_HELP)
    m.add_argument("--review-from", metavar="DIR", help=REVIEW_FROM)
    m.add_argument("--decide", action="store_const", const="1", help=DECIDE)
    m.add_argument("--finder-passes", choices=("1", "2"), help=PASSES)
    m.add_argument("--judge", choices=("auto", "sonnet"), help=JUDGE)
    m.add_argument("--state", choices=STATE_MODES, help=STATE)
    w = sub.add_parser("swr", help="SWR-Bench: fetch the pinned upstream, draw the sample, run and judge")
    w.add_argument("action", choices=("fetch", "sample", "run"))
    w.add_argument("--issue", type=int, default=28, help="sample: PRs with a functional issue")
    w.add_argument("--clean", type=int, default=12, help="sample: clean PRs")
    w.add_argument("--seed", type=int, default=20261122)
    w.add_argument("--limit", type=int)
    w.add_argument("--skip-scored", metavar="SCORE_FILE", help="run only the PRs that file did not score")
    w.add_argument("--parallel", type=int, default=2, help="PRs reviewed at once")
    w.add_argument("--effort", default="standard", choices=("quick", "standard", "deep"))
    w.add_argument("--harness")
    w.add_argument("--model")
    w.add_argument("--verify-model")
    w.add_argument("--decompose", choices=[d.value for d in Decompose], help="review units (exports ARBITER_DECOMPOSE)")
    w.add_argument("--review-from", metavar="DIR", help=REVIEW_FROM)
    w.add_argument("--decide", action="store_const", const="1", help=DECIDE)
    w.add_argument("--state", choices=STATE_MODES, help=STATE)
    r = sub.add_parser("aacr", help="AACR-Bench v2: fetch the pinned dataset, run and judge (file-level coverage)")
    r.add_argument("action", choices=("fetch", "run", "rescore"))
    r.add_argument("--runs", nargs="+", metavar="TS", help="rescore: result folders under eval/results/aacr/")
    r.add_argument("--label", action="append", help="rescore: one name per --runs folder, in order")
    r.add_argument("--lang", help="python,ts,go,rust (or a dataset language name)")
    r.add_argument("--pr", action="append", help=PR_HELP)
    r.add_argument("--split", choices=("dev", "heldout"), help=SPLIT)
    r.add_argument("--limit", type=int)
    r.add_argument("--effort", default="standard", choices=("quick", "standard", "deep"))
    r.add_argument("--harness")
    r.add_argument("--model")
    r.add_argument("--verify-model")
    r.add_argument("--decompose", choices=[d.value for d in Decompose], help="review units (exports ARBITER_DECOMPOSE)")
    r.add_argument("--review-from", metavar="DIR", help=REVIEW_FROM)
    r.add_argument("--decide", action="store_const", const="1", help=DECIDE)
    r.add_argument("--finder-passes", choices=("1", "2"), help=PASSES)
    r.add_argument("--judge", choices=("auto", "sonnet"), help=JUDGE)
    r.add_argument("--state", choices=STATE_MODES, help=STATE)
    sl = sub.add_parser("slop", help="deslop/unslop findings on AACR PRs (harvest: no LLM) and judge labels")
    sl.add_argument("action", choices=("harvest", "label"))
    sl.add_argument("--pr", action="append", help=PR_HELP)
    sl.add_argument("--parallel", type=int, default=3, help="PRs (harvest) or findings (label) at once")
    sl.add_argument("--fresh", action="store_true", help="harvest: ignore the saved state and scan every PR again")
    sl.add_argument("--results", metavar="FILE", help="label: an eval/results/slop-<stamp>.json harvest")
    sl.add_argument("--sample", type=int, default=20, help="label: findings in the spot-check file")
    sl.add_argument("--cap", type=int, default=10, help="label: at most N findings per PR and detector (seeded)")
    sl.add_argument("--seed", type=int, default=20261223, help="label: spot-check sample seed")
    sl.add_argument("--harness")
    sl.add_argument("--verify-model", help="label: the judge model")
    rf = sub.add_parser("refactor", help="python-refactor skill: rule round trip, RefactorBench, mined commits, labels")
    rf.add_argument("action", choices=("rules", "rb-fetch", "rb-baseline", "rb-run", "mine", "sample", "labels"))
    rf.add_argument("--harness")
    rf.add_argument("--model")
    rf.add_argument("--verify-model")
    rf.add_argument("--parallel", type=int, default=3, help="tasks run at once")
    rf.add_argument("--limit", type=int)
    rf.add_argument("--filter", help="substring of the rule folder or task name")
    rf.add_argument("--runs", type=int, default=1, help="rb-run: runs per task")
    rf.add_argument("--seed", type=int, default=20261130)
    rf.add_argument("--repo", default="sentry", help="mine/sample: repository key")
    rf.add_argument("--n", type=int, default=30, help="mine: commits; sample: hits")
    rf.add_argument("--yes", action="store_true", help="rb-run: confirm a full multi-run")
    c = sub.add_parser("calibrate", help="judge calibration (#38): blind labelling sheet, then TPR/TNR against it")
    c.add_argument("action", choices=("sheet", "score"))
    c.add_argument("--judge", dest="bench", choices=calibrate.BENCHES, help="sheet: the benchmark judge to sample")
    c.add_argument("--n", type=int, default=60, help="sheet: pairs, half judge-positive and half judge-negative")
    c.add_argument("--seed", type=int, default=1, help="sheet: draw and row-order seed")
    c.add_argument("--max-judged", type=int, default=600, help="sheet: at most N judge calls while drawing")
    c.add_argument("--sheet", metavar="CSV", help="score: a labelled eval/results/calibrate-<judge>-<stamp>.csv")
    c.add_argument("--harness")
    c.add_argument("--verify-model", help="sheet: the judge model")
    a = ap.parse_args(argv)
    suites = {
        "seeded": seeded,
        "martian": martian,
        "swr": swr,
        "aacr": aacr,
        "refactor": refactor,
        "slop": slopharvest,
        "calibrate": calibrate,
    }
    return suites[a.suite].main(a)
