"""Sum the per-request token usage recorded in an omp subagent session file (JSONL)."""

import json
import sys


def totals(path: str) -> dict[str, float]:
    sums = {"requests": 0, "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0, "cost": 0.0}
    with open(path) as f:
        for line in f:
            rec = json.loads(line)
            usage = (rec.get("message") or {}).get("usage") or rec.get("usage")
            if not usage:
                continue
            sums["requests"] += 1
            for k in ("input", "output", "cacheRead", "cacheWrite", "totalTokens"):
                sums[k] += usage.get(k, 0)
            sums["cost"] += usage.get("cost", {}).get("total", 0.0)
    return sums


if __name__ == "__main__":
    for p in sys.argv[1:]:
        t = totals(p)
        print(p.rsplit("/", 1)[-1], json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in t.items()}))
