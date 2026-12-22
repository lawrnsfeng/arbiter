#!/usr/bin/env python3
"""Run the cases through app.classify and write results in the gate's format (references/gates.md §1).

The model here is a FakeModel that answers from a JSON file of recorded replies, so the example runs with no
key and no cost. A real runner swaps FakeModel for the provider client and keeps everything else.

    python runner.py --out results.jsonl [--model-file fixtures/model.json] [--reps 2]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app import classify

HERE = Path(__file__).resolve().parent


class ReplayMiss(Exception):
    """The model file has no reply for this prompt: an infra error, never a graded fail."""


class FakeModel:
    def __init__(self, path: Path) -> None:
        data = json.loads(path.read_text())
        self.model: str = data["model"]
        self.replies: dict[str, str] = data["replies"]
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        for text, reply in self.replies.items():
            if prompt.endswith(f"Message: {text}"):
                return reply
        raise ReplayMiss(prompt[-60:])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", required=True)
    p.add_argument("--model-file", default=str(HERE / "fixtures" / "model.json"))
    p.add_argument("--reps", type=int, default=2)
    a = p.parse_args(argv)
    model = FakeModel(Path(a.model_file))
    cases = [json.loads(line) for line in (HERE / "cases.jsonl").read_text().splitlines() if line.strip()]
    rows = []
    for case in cases:
        for rep in range(a.reps):
            row = {"case": case["id"], "rep": rep, "critical": case["critical"], "model": model.model, "attempts": 1}
            try:
                label = classify(case["input"], model)
            except ReplayMiss:
                row |= {"status": "error", "pass": None}
            else:
                row |= {"status": "ok", "pass": label == case["expect"]}
            rows.append(row)
    Path(a.out).write_text("".join(json.dumps(r) + "\n" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
