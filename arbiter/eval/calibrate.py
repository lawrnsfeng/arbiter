"""Judge calibration (#38): a blind labelling sheet of (finding, reference) pairs per benchmark judge, sampled half
judge-positive and half judge-negative, and the judge's agreement with the human labels as true-positive and
true-negative rates.

A pair is the unit each benchmark's scorer judges: AACR pairs a finding with a reference comment on the same file,
Martian pairs it with every golden comment of the PR, SWR-Bench with every ground-truth change of the PR. The
verdict comes from the judge the benchmark scores with: AACR and Martian ask Clef first and the LLM judge when Clef
is not confident (the key records which one decided), SWR-Bench asks its official prompt with a one-finding review."""

import argparse
import csv
import json
import random
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import ArbiterExit, harness
from . import aacr, clef, martian, swr
from .common import NON_WORD, RESULTS, apply_models, models, provenance, stamp, wilson, write_summary

BENCHES = ("aacr", "martian", "swr")
FIELDS = ("pair_id", "benchmark", "file", "finding", "reference", "human_label", "clear", "note")
MATCH, NO_MATCH = frozenset({"match", "yes", "y", "1", "true"}), frozenset({"no-match", "no", "n", "0", "false"})
CLEAR = frozenset({"yes", "y", "1", "true", "clear"})
GATE = 0.90  # #38: a judge below this on clear cases is not used to gate

# one judge call: per reference index the verdict (None: the judge failed), and who decided ("clef" or "llm")
type Verdicts = tuple[dict[int, bool | None], str]
type Candidate = dict[str, Any]


def _main(report: Path) -> list[dict[str, Any]]:
    return [f for f in json.loads(report.read_text()).get("findings", []) if f.get("placement") == "main"]


def _decided(judge: Callable[[], Any]) -> tuple[Any, str]:
    """Run a Clef-first judge and say who decided: any LLM judge call means Clef was not confident."""
    before = harness.CALLS["judge"]
    out = judge()
    return out, "llm" if harness.CALLS["judge"] > before else "clef"


def _aacr() -> tuple[list[Candidate], dict[str, Callable[[], Verdicts]]]:
    items = json.loads((aacr.DATA / "positive_samples.json").read_text())
    comments = {NON_WORD.sub("-", i["githubPrUrl"].split("github.com/")[1]): aacr._comments(i) for i in items}
    cands: list[Candidate] = []
    groups: dict[str, Callable[[], Verdicts]] = {}
    for report in sorted(RESULTS.glob("aacr/*/*/report.json")):
        pr = report.parent.name
        for f in _main(report):
            refs = [
                (i, c) for i, c in enumerate(comments.get(pr, [])) if aacr._norm(c["path"]) == aacr._norm(f["file"])
            ]
            if not refs:
                continue
            text = f"{f['file']}:{f['line']} {f['claim']} {f.get('fix', '')}".strip()
            g = f"aacr:{pr}:{text}"

            def judge(f: dict[str, Any] = f, refs: list[tuple[int, dict[str, Any]]] = refs) -> Verdicts:
                m, by = _decided(lambda: aacr._judge(f, refs))
                return {i: None if m is None else i in m for i, _ in refs}, by

            groups[g] = judge
            cands += [
                {"benchmark": "aacr", "item": pr, "file": f["file"], "finding": text, "reference": aacr._ref_text(c)}
                | {"group": g, "ref": i}
                for i, c in refs
            ]
    return cands, groups


def _martian() -> tuple[list[Candidate], dict[str, Callable[[], Verdicts]]]:
    golden = {
        NON_WORD.sub("-", e["url"].split("github.com/")[1]): e["comments"]
        for p in sorted(martian.GOLDEN.glob("*.json"))
        if not p.name.endswith("SOURCE.json")
        for e in json.loads(p.read_text())
    }
    cands: list[Candidate] = []
    groups: dict[str, Callable[[], Verdicts]] = {}
    for report in sorted(RESULTS.glob("martian/*/*/report.json")):
        pr = report.parent.name
        for f in _main(report):
            text = f"{f['file']}:{f['line']} {f['claim']}"
            for i, c in enumerate(golden.get(pr, [])):
                g = f"martian:{pr}:{text}:{i}"

                def judge(f: dict[str, Any] = f, i: int = i, comment: str = c["comment"]) -> Verdicts:
                    v, by = _decided(lambda: martian._judge(f, comment))
                    return {i: v}, by

                groups[g] = judge
                cands.append(
                    {"benchmark": "martian", "item": pr, "file": f["file"], "finding": text, "reference": c["comment"]}
                    | {"group": g, "ref": i}
                )
    return cands, groups


def _change_text(c: dict[str, Any]) -> str:
    """A ground-truth change as the official judge prompt shows it."""
    return (
        f"[{c['change_type']}] {c['change_discussion']['discussion_summary']}\n"
        f"{c['change_introducing']['code_snippet']}"
    )


def _swr() -> tuple[list[Candidate], dict[str, Callable[[], Verdicts]]]:
    data = swr._load()
    cands: list[Candidate] = []
    groups: dict[str, Callable[[], Verdicts]] = {}
    off: types.ModuleType | None = None  # the upstream judge module, loaded on the first judge call
    for report in sorted(RESULTS.glob("swr/*/*/report.json")):
        iid = report.parent.name
        if not (d := data.get(iid)) or not d["change_introduced"]:
            continue  # a clean PR has no ground-truth change to pair with
        verdict = json.loads(report.read_text())["verdict"]
        for f in _main(report):
            text = swr.render({"verdict": verdict, "findings": [f]})
            g = f"swr:{iid}:{text}"

            def judge(d: dict[str, Any] = d, text: str = text) -> Verdicts:
                nonlocal off
                off = off or swr._official()
                res = swr.judge(off, d, text)
                if isinstance(res, str):
                    return dict.fromkeys(range(len(d["changes"])), None), "llm"
                hits = {p["id"]: p["hit"] == "YES" for p in res["gt_points"]}
                return {i: hits.get(f"GT-POINT-{i + 1}") for i in range(len(d["changes"]))}, "llm"

            groups[g] = judge
            cands += [
                {"benchmark": "swr", "item": iid, "file": f["file"], "finding": text, "reference": _change_text(c)}
                | {"group": g, "ref": i}
                for i, c in enumerate(d["changes"])
            ]
    return cands, groups


SOURCES: dict[str, Callable[[], tuple[list[Candidate], dict[str, Callable[[], Verdicts]]]]] = {
    "aacr": _aacr,
    "martian": _martian,
    "swr": _swr,
}


def _unique(cands: list[Candidate]) -> list[Candidate]:
    """One candidate per (item, finding text, reference): repeated runs of a PR often report the same finding."""
    seen: dict[tuple[str, str, int], Candidate] = {}
    for c in cands:
        seen.setdefault((c["item"], c["finding"], c["ref"]), c)
    return list(seen.values())


def draw(
    cands: list[Candidate], groups: dict[str, Callable[[], Verdicts]], n: int, seed: int, max_judged: int
) -> tuple[list[Candidate], dict[str, Any]]:
    """Candidates in seeded order, judged on the way, kept until n//2 judge-positive and n - n//2 judge-negative
    pairs are drawn (or the candidates or the judge-call cap run out). A pair the judge could not decide is
    skipped."""
    want = {True: n // 2, False: n - n // 2}
    done: dict[str, Verdicts] = {}
    picked: list[Candidate] = []
    stopped = "candidates ran out"
    for c in random.Random(seed).sample(cands, len(cands)):
        if not any(want.values()):
            break
        if c["group"] not in done:
            if len(done) >= max_judged:
                stopped = f"judge-call cap {max_judged} reached"
                break
            done[c["group"]] = groups[c["group"]]()
        verdicts, by = done[c["group"]]
        if (v := verdicts.get(c["ref"])) is None or not want[v]:
            continue
        want[v] -= 1
        picked.append(c | {"verdict": v, "decided_by": by})
    if not any(want.values()):
        stopped = "strata full"
    return picked, {
        "candidates": len(cands),
        "judged": len(done),
        "stopped": stopped,
        "positives": sum(p["verdict"] for p in picked),
        "negatives": sum(not p["verdict"] for p in picked),
    }


def sheet_markdown(rows: list[dict[str, str]], name: str) -> str:
    out = [
        f"# Judge calibration sheet {name}\n",
        "Label each pair in the CSV: `human_label` = `match` (the finding expresses the reference's concern) or "
        "`no-match`; `clear` = `yes` when the call is not a judgement call; `note` optional. This page is a "
        "read-only twin.\n",
    ]
    for r in rows:
        out += [
            f"## {r['pair_id']} · {r['benchmark']} · {r['file']}\n",
            f"**Finding**\n\n```\n{r['finding']}\n```\n",
            f"**Reference**\n\n```\n{r['reference']}\n```\n",
        ]
    return "\n".join(out)


def sheet(a: argparse.Namespace) -> int:
    cands, groups = SOURCES[a.bench]()
    cands = _unique(cands)
    settings = apply_models(a)
    before = harness.CALLS["judge"]
    picked, stats = draw(cands, groups, a.n, a.seed, a.max_judged)
    llm_calls = harness.CALLS["judge"] - before
    rng = random.Random(f"{a.seed}:shuffle")
    rng.shuffle(picked)
    ts = stamp()
    name = f"calibrate-{a.bench}-{ts}"
    rows = [
        {"pair_id": f"P{k:03d}", "human_label": "", "clear": "", "note": ""}
        | {f: p[f] for f in ("benchmark", "file", "finding", "reference")}
        for k, p in enumerate(picked, 1)
    ]
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (csv_path := RESULTS / f"{name}.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({f: r[f] for f in FIELDS} for r in rows)
    (md := RESULTS / f"{name}.md").write_text(sheet_markdown(rows, name))
    key = {
        "benchmark": a.bench,
        "sheet": csv_path.name,
        "n": a.n,
        "seed": a.seed,
        **stats,
        "judge_calls": {"llm": llm_calls, "clef": clef.stats()},
        "pairs": {
            r["pair_id"]: {k: p[k] for k in ("verdict", "decided_by", "item", "ref")}
            for r, p in zip(rows, picked, strict=True)
        },
        "provenance": provenance(a.bench) | models(settings),
    }
    (key_path := RESULTS / f"{name}-key.json").write_text(json.dumps(key, indent=2))
    print(
        f"{a.bench}: {len(rows)} pairs ({stats['positives']} judge-positive, {stats['negatives']} judge-negative) "
        f"from {stats['candidates']} candidates, {stats['judged']} judged; {stats['stopped']}; "
        f"LLM judge calls {llm_calls}, Clef {clef.stats()}\nsheet {csv_path}\ntwin  {md}\n"
        f"key   {key_path} (do not open before labelling)"
    )
    return 0


def _label(value: str, pair: str) -> bool | None:
    v = value.strip().lower()
    if not v:
        return None
    if v in MATCH or v in NO_MATCH:
        return v in MATCH
    raise ArbiterExit(2, f"arbiter: {pair}: human_label {value!r} is neither match nor no-match")


def rates(rows: list[tuple[bool, bool]]) -> dict[str, Any]:
    """(judge verdict, human label) pairs -> TPR = judge match | human match, TNR = judge no-match | human
    no-match, each with a Wilson 95% interval."""
    pos = [j for j, h in rows if h]
    neg = [not j for j, h in rows if not h]
    return {
        "labelled": len(rows),
        "human_match": len(pos),
        "tpr": round(sum(pos) / len(pos), 3) if pos else None,
        "tpr_ci95": wilson(sum(pos), len(pos)),
        "human_no_match": len(neg),
        "tnr": round(sum(neg) / len(neg), 3) if neg else None,
        "tnr_ci95": wilson(sum(neg), len(neg)),
    }


def agreement(labelled: list[dict[str, str]], pairs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Rates over every labelled pair, over the clear ones, and per deciding judge; unlabelled rows are skipped."""
    rows = [
        (pairs[r["pair_id"]], h, r.get("clear", "").strip().lower() in CLEAR)
        for r in labelled
        if (h := _label(r.get("human_label", ""), r["pair_id"])) is not None
    ]
    subsets = {"all": rows, "clear": [x for x in rows if x[2]]}
    for by in sorted({p["decided_by"] for p, _, _ in rows}):
        subsets[f"decided by {by}"] = [x for x in rows if x[0]["decided_by"] == by]
    out = {name: rates([(p["verdict"], h) for p, h, _ in sub]) for name, sub in subsets.items()}
    clear = out["clear"]
    gates = clear["tpr"] is not None and clear["tnr"] is not None and min(clear["tpr"], clear["tnr"]) >= GATE
    return {
        "subsets": out,
        "skipped_unlabelled": len(labelled) - len(rows),
        "gate": {"threshold": GATE, "may_gate": gates},
    }


def score(a: argparse.Namespace) -> int:
    path = Path(a.sheet)
    key_path = path.with_name(f"{path.stem}-key.json")
    if not key_path.exists():
        raise ArbiterExit(2, f"arbiter: no key {key_path} next to the sheet")
    key = json.loads(key_path.read_text())
    with path.open(newline="") as fh:
        labelled = list(csv.DictReader(fh))
    if unknown := sorted({r["pair_id"] for r in labelled} - key["pairs"].keys()):
        raise ArbiterExit(2, f"arbiter: pair ids not in the key: {', '.join(unknown)}")
    result = agreement(labelled, key["pairs"])
    summary = {"benchmark": key["benchmark"], "sheet": path.name, **result, "judge": key["provenance"]}
    out = write_summary(f"{path.stem}-score", summary)
    print(
        "| Judge | Subset | Labelled | Human match | TPR | 95% CI | Human no-match | TNR | 95% CI |\n"
        "|---|---|---|---|---|---|---|---|---|"
    )
    for name, s in result["subsets"].items():
        cells = [key["benchmark"], name, s["labelled"], s["human_match"], s["tpr"], s["tpr_ci95"]]
        cells += [s["human_no_match"], s["tnr"], s["tnr_ci95"]]
        print("| " + " | ".join("-" if c is None else str(c) for c in cells) + " |")
    verdict = "may gate" if result["gate"]["may_gate"] else "is not used to gate"
    print(
        f"\n{key['benchmark']} judge {verdict} (rule #38: TPR and TNR on clear cases >= {GATE}); "
        f"{result['skipped_unlabelled']} unlabelled rows skipped\nscore {out}"
    )
    return 0


def main(a: argparse.Namespace) -> int:
    if a.action == "score":
        if not a.sheet:
            print(
                "arbiter: eval calibrate score needs --sheet eval/results/calibrate-<judge>-<stamp>.csv",
                file=sys.stderr,
            )
            return 2
        return score(a)
    if not a.bench:
        print("arbiter: eval calibrate sheet needs --judge aacr|martian|swr", file=sys.stderr)
        return 2
    return sheet(a)
