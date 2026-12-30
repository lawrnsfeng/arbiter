"""arbiter command line. Exit codes: 0 pass, 1 block, 2 usage/config, 3 empty diff, 4 diff too large, 5 internal."""

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

from . import ArbiterExit, harness, options, report, sandbox
from . import findings as F
from . import pipeline as P
from .lang import REVIEWED
from .model import Decompose, Effort
from .plan import Plan
from .rundir import RunDir

EFFORTS = [e.value for e in Effort]
DECOMPOSE = [d.value for d in Decompose]
STAGES = ("gates", "merge", "tally", "gate", "report")
# subcommands with their own parser: they get every argument after the name (REMAINDER drops a leading --flag)
PASSTHROUGH = (
    "eval", "ledger", "behaviours", "owner", "tools", "upstream", "options", "preset", "slop", "evolve", "feedback",
    "rules",
)  # fmt: skip
EXEC_KEYS = ("exec_id", "cmd", "exit_code", "stdout_tail", "stderr_tail", "duration_s", "timed_out")


def _positive(text: str) -> int:
    """argparse type: a bad --jobs or ARBITER_JOBS is a usage error (exit 2), not a crash."""
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"expected a positive integer, got {text!r}")
    return int(text)


def _decompose(text: str) -> str:
    """argparse type, applied to the ARBITER_DECOMPOSE default too: a bad mode is a usage error (exit 2)."""
    if text not in DECOMPOSE:
        raise argparse.ArgumentTypeError(f"expected one of {', '.join(DECOMPOSE)}, got {text!r}")
    return text


def _effort(text: str) -> str:
    """argparse type, applied to the ARBITER_EFFORT default too: a bad effort is a usage error (exit 2)."""
    if text not in EFFORTS:
        raise argparse.ArgumentTypeError(f"expected one of {', '.join(EFFORTS)}, got {text!r}")
    return text


def _shared_args(p: argparse.ArgumentParser) -> None:
    """Flags `run` and `plan` share: effort, decompose and the preset."""
    p.add_argument(
        "--effort",
        type=_effort,
        default=options.value("effort"),
        help=f"{' | '.join(EFFORTS)} (default standard, or ARBITER_EFFORT)",
    )
    p.add_argument(
        "--decompose",
        type=_decompose,
        default=options.value("decompose"),
        help=f"review units: {' | '.join(DECOMPOSE)} (default ocr, or ARBITER_DECOMPOSE)",
    )
    p.add_argument("--preset", help=options.OPTIONS["preset"].help)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="arbiter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    # run and plan list every run option below their flags
    epilog, raw = options.epilog(), argparse.RawDescriptionHelpFormatter
    r = sub.add_parser("run", help="full review pipeline", epilog=epilog, formatter_class=raw)
    r.add_argument("base_pos", nargs="?", help=argparse.SUPPRESS)
    r.add_argument("--repo", default=".")
    r.add_argument("--base")
    r.add_argument("--lang", help="comma list: python,go,rust,typescript")
    r.add_argument("--harness", choices=harness.HARNESSES)
    r.add_argument("--model", help="finders, A0 and SPEC (default: Haiku)")
    r.add_argument("--verify-model", help="verifier, proof agent and eval judge (default: Sonnet)")
    r.add_argument(
        "--decide",
        action="store_const",
        const="1",
        help="one capped Opus decision call at the end of the run (ARBITER_DECIDE_MODEL, ARBITER_DECIDE_MAX_USD)",
    )
    r.add_argument(
        "--uipbt",
        action="store_const",
        const="1",
        help="run e2e/bombadil UI specs on HEAD in the sandbox; needs [uipbt] serve and origin (ARBITER_UIPBT)",
    )
    r.add_argument(
        "--finder-passes",
        choices=("1", "2"),
        help="per-unit finder passes merged by location (ARBITER_FINDER_PASSES, default 2)",
    )
    r.add_argument(
        "--state", choices=("enforce", "report", "off"), help="state-machine gate (ARBITER_STATE, default enforce)"
    )
    r.add_argument(
        "--state-max-targets",
        type=_positive,
        help="state targets modelled by agents, likeliest stateful first (ARBITER_STATE_MAX_TARGETS, default 20)",
    )
    r.add_argument(
        "--gates",
        choices=("enforce", "report"),
        help="build/type/test gates that gave no result withhold a pass (ARBITER_GATES, default enforce)",
    )
    r.add_argument(
        "--issue",
        type=_positive,
        action="append",
        help="issue whose Decisions section and acceptance criteria bind this change (repeatable; ARBITER_ISSUES)",
    )
    r.add_argument("--out", type=Path)
    r.add_argument("--jobs", type=_positive, default=options.value("jobs"), help="agent calls at once")
    r.add_argument("--max-agents", type=int, default=300)
    _shared_args(r)
    pl = sub.add_parser("plan", help="plan only (writes RUN/plan.json)", epilog=epilog, formatter_class=raw)
    pl.add_argument("run", type=Path)
    pl.add_argument("--repo", default=".")
    pl.add_argument("--base")
    pl.add_argument("--lang")
    pl.add_argument("--max-agents", type=int, default=300)
    _shared_args(pl)
    for name in STAGES:
        sub.add_parser(name).add_argument("run", type=Path)
    sb = sub.add_parser("sandbox")
    sb.add_argument("action", choices=("prepare", "exec", "clean", "selftest"))
    sb.add_argument("run", type=Path)
    sb.add_argument("--base", action="store_true", help="exec: run in the base worktree")
    sb.add_argument("--timeout", type=int, default=300)
    sb.add_argument("rest", nargs=argparse.REMAINDER)
    sub.add_parser("eval").add_argument("rest", nargs=argparse.REMAINDER)
    lg = sub.add_parser("ledger", help="decision ledger: list, show ID, render, check")
    lg.add_argument("rest", nargs=argparse.REMAINDER)
    bh = sub.add_parser("behaviours", help="test-name catalog (list) and diff-scoped test-name lint (lint)")
    bh.add_argument("rest", nargs=argparse.REMAINDER)
    ow = sub.add_parser("owner", help="owner model: seed, record, prefer, show, lean, path")
    ow.add_argument("rest", nargs=argparse.REMAINDER)
    fb = sub.add_parser("feedback", help="accept|dismiss RUN ID...; list, rates: the owner's verdicts on findings")
    fb.add_argument("rest", nargs=argparse.REMAINDER)
    ru = sub.add_parser("rules", help="mine, list, show ID: candidate ast-grep rules from accepted findings")
    ru.add_argument("rest", nargs=argparse.REMAINDER)
    tl = sub.add_parser("tools", help="install NAME...: install pinned ephemeral tools now")
    tl.add_argument("rest", nargs=argparse.REMAINDER)
    up = sub.add_parser("upstream", help="check: pinned upstream tools against their latest releases")
    up.add_argument("rest", nargs=argparse.REMAINDER)
    op = sub.add_parser("options", help="every option with its current value and source; render, check")
    op.add_argument("rest", nargs=argparse.REMAINDER)
    ps = sub.add_parser("preset", help="named presets: list, show, save, use, delete")
    ps.add_argument("rest", nargs=argparse.REMAINDER)
    sl = sub.add_parser("slop", help="[PATH...]: deslop and unslop checks on a working tree, each with a proposed fix")
    sl.add_argument("rest", nargs=argparse.REMAINDER)
    ev = sub.add_parser(
        "evolve", add_help=False, help="aa|cycle|null|guard|status|mine|tick: gated self-improvement of the briefs"
    )
    ev.add_argument("rest", nargs=argparse.REMAINDER)
    return ap


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv[:1] in (["run"], ["plan"]):  # presets become ARBITER_* defaults before the parser reads them
            pre = argparse.ArgumentParser(add_help=False)
            pre.add_argument("--preset")
            pre.add_argument("--repo", default=".")
            k, _ = pre.parse_known_args(argv[1:])
            options.apply(k.preset, Path(k.repo))
        ap = _parser()
        a, extra = ap.parse_known_args(argv)
        if a.cmd in PASSTHROUGH:
            a.rest = argv[1:]
        elif extra:
            ap.error(f"unrecognized arguments: {' '.join(extra)}")
        return _dispatch(a)
    except ArbiterExit as e:
        print(e.message, file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        raise
    except Exception:  # the exit-code contract: any unexpected failure is 5, never a silent pass
        traceback.print_exc()
        print("arbiter: internal failure", file=sys.stderr)
        return 5


def _langs(s: str | None) -> list[str] | None:
    if not s:
        return None
    langs = [x.strip() for x in s.split(",") if x.strip()]
    if bad := [x for x in langs if x not in REVIEWED]:
        raise ArbiterExit(2, f"arbiter: unknown language {','.join(bad)} ({', '.join(REVIEWED)})")
    return langs


def _plan(run: RunDir) -> Plan:
    if (p := run.load("plan.json")) is None:
        raise ArbiterExit(2, f"arbiter: no plan.json in {run.path}")
    return p


def _verdict_exit(run: RunDir, v: str) -> int:
    print(f"verdict {v.upper()} · report {run / 'report.md'}")
    return 1 if v == "block" else 0


def _export_run_env(a: argparse.Namespace) -> None:
    """`run` flags become the environment the pipeline and agents read."""
    if a.issue:
        os.environ["ARBITER_ISSUES"] = ",".join(map(str, a.issue))
    for flag, env in (
        ("harness", "ARBITER_HARNESS"),
        ("model", "ARBITER_MODEL"),
        ("verify_model", "ARBITER_VERIFY_MODEL"),
        ("decide", "ARBITER_DECIDE"),
        ("gates", "ARBITER_GATES"),
        ("finder_passes", "ARBITER_FINDER_PASSES"),
        ("state", "ARBITER_STATE"),
        ("uipbt", "ARBITER_UIPBT"),
        ("state_max_targets", "ARBITER_STATE_MAX_TARGETS"),
    ):
        if value := getattr(a, flag):
            os.environ[env] = str(value)


def _dispatch(a: argparse.Namespace) -> int:
    match a.cmd:
        case "run":
            _export_run_env(a)
            if options.value("decide") == "1":  # a bad decide model or cap is a usage error before any work
                harness.decide_model()
                harness.decide_max_usd()
            # resolve models (cost ceiling included) and check each one answers, before any review work
            harness.preflight(harness.settings())
            path, v = P.run_all(
                Path(a.repo),
                base=a.base or a.base_pos,
                effort=a.effort,
                langs=_langs(a.lang),
                out=a.out,
                jobs=a.jobs,
                max_agents=a.max_agents,
                decompose_mode=a.decompose,
            )
            return _verdict_exit(RunDir(path), v)
        case "plan":
            p = P.plan(
                RunDir(a.run),
                Path(a.repo),
                base_ref=a.base,
                effort=a.effort,
                langs=_langs(a.lang),
                max_agents=a.max_agents,
                decompose_mode=a.decompose,
            )
            print(
                json.dumps(
                    {
                        "units": len(p["units"]),
                        "decompose": p["decompose"],
                        "churn": [u["churn"] for u in p["units"]],
                        "tasks": len(p["schedule"]["tasks"]),
                        "once": p["schedule"]["once"],
                        "tools": [t["name"] for t in p["tools"]],
                    },
                    indent=1,
                )
            )
            return 0
        case "sandbox":
            return _sandbox(a)
        case "eval":
            from .eval import main as eval_main

            return eval_main(a.rest)
        case "ledger":
            from .ledger import main as ledger_main

            return ledger_main(a.rest)
        case "behaviours":
            from .behaviours import main as behaviours_main

            return behaviours_main(a.rest)
        case "owner":
            from .owner import main as owner_main

            return owner_main(a.rest)
        case "feedback":
            from .feedback import main as feedback_main

            return feedback_main(a.rest)
        case "rules":
            from .rules import main as rules_main

            return rules_main(a.rest)
        case "tools":
            from .tools import main as tools_main

            return tools_main(a.rest)
        case "upstream":
            from .upstream import main as upstream_main

            return upstream_main(a.rest)
        case "options":
            return options.main(a.rest)
        case "preset":
            return options.preset_main(a.rest)
        case "slop":
            from .slop import main as slop_main

            return slop_main(a.rest)
        case "evolve":
            from .evolve import main as evolve_main

            return evolve_main(a.rest)
    run = RunDir(a.run)
    p = _plan(run)
    match a.cmd:
        case "gates":
            P.gates(run, p)
        case "merge":
            P.merge(run, p)
        case "tally":
            votes = run.load("votes.json", {})
            cands = run.load("candidates.json", [])
            for f in cands:
                F.tally(f, votes.get(f["id"], []), p["effort"])
            run.save("tallied.json", cands)
        case "gate":
            P.feedback_gate(run, p, P.final_gate(run, p))
        case "report":
            allf = run.load("final.json", [])
            v = F.verdict(allf)
            report.write(run.path, p, allf, v)
            return _verdict_exit(run, v)
    return 0


def _sandbox(a: argparse.Namespace) -> int:
    path = a.run.resolve()
    match a.action:
        case "selftest":
            ok, rows = sandbox.selftest(path)
            width = max(len(n) for n, _ in rows)
            for n, s in rows:
                print(f"{n:<{width}}  {s}")
            return 0 if ok else 1
        case "exec":
            cmd = a.rest[1:] if a.rest[:1] == ["--"] else a.rest
            if not cmd:
                raise ArbiterExit(2, "arbiter: sandbox exec needs -- CMD...")
            if not sandbox.available(path):
                raise ArbiterExit(2, f"arbiter: sandbox not ready in {path}")
            rec = sandbox.exec_(path, cmd, base=a.base, timeout=a.timeout)
            print(json.dumps({k: rec[k] for k in EXEC_KEYS}, indent=1))  # type: ignore[literal-required]
            return 0
        case "prepare":
            print(P.prepare(RunDir(path), _plan(RunDir(path)))["status"])
            return 0
        case _:
            sandbox.clean(path, Path(_plan(RunDir(path))["repo"]))
            return 0


if __name__ == "__main__":
    sys.exit(main())
