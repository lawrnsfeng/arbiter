"""Run a candidate as a 5% canary next to a 5% baseline and judge it.

The judge follows the steps in Spinnaker's "How canary judgment works" page (default
NetflixACAJudge), simplified: per-interval samples, a one-sided Mann-Whitney U test at 98%
confidence, an `allowedIncrease` effect-size gate, `critical` metrics that zero the score,
and pass/marginal thresholds on the weighted score. It is a teaching model, not Kayenta.

Usage: python canary.py v2   (or v3)
"""

import random
import sys
from statistics import mean

from scipy.stats import mannwhitneyu

from service import VERSIONS, Db

INTERVALS, PER_INTERVAL = 20, 400
SPLIT = {"production": 0.90, "baseline": 0.05, "canary": 0.05}
METRICS = [  # name, allowed increase ratio, critical
    ("error_rate", 1.0, True),
    ("db_calls_per_request", 1.2, False),
]
PASS, MARGINAL = 95, 75


def request(rng: random.Random) -> dict:
    items = [{"sku": rng.choice(list(Db.PRICES)), "qty": rng.randint(1, 3)} for _ in range(rng.randint(1, 4))]
    roll = rng.random()
    cart: dict = {"items": items}
    if roll < 0.20:
        cart["coupon"] = ""  # web form posts an empty field
    elif roll < 0.30:
        cart["coupon"] = "TEN"
    return cart


def serve(candidate: str, seed: int = 7) -> dict[str, dict[str, list[float]]]:
    rng = random.Random(seed)
    code = {"production": VERSIONS["v1"], "baseline": VERSIONS["v1"], "canary": VERSIONS[candidate]}
    series: dict[str, dict[str, list[float]]] = {p: {m: [] for m, _, _ in METRICS} for p in SPLIT}
    for _ in range(INTERVALS):
        n = dict.fromkeys(SPLIT, 0)
        err = dict.fromkeys(SPLIT, 0)
        dbs = {p: Db() for p in SPLIT}
        for _ in range(PER_INTERVAL):
            pop = rng.choices(list(SPLIT), weights=list(SPLIT.values()))[0]
            n[pop] += 1
            try:
                code[pop](dbs[pop], request(rng))
            except KeyError:
                err[pop] += 1
        for p in SPLIT:
            series[p]["error_rate"].append(err[p] / max(n[p], 1))
            series[p]["db_calls_per_request"].append(dbs[p].calls / max(n[p], 1))
    return series


def classify(base: list[float], can: list[float], allowed: float) -> tuple[str, float]:
    ratio = mean(can) / mean(base) if mean(base) else float("nan")
    if base == can or len(set(base + can)) == 1:
        return "Pass", 1.0
    p = mannwhitneyu(can, base, alternative="greater").pvalue
    if p >= 0.02:  # 98% confidence, as the default judge
        return "Pass", ratio
    if ratio == ratio and ratio <= allowed:  # NaN ratio skips the effect-size gate
        return "Pass", ratio
    return "High", ratio


def judge(series: dict[str, dict[str, list[float]]]) -> str:
    results = []
    for name, allowed, critical in METRICS:
        label, ratio = classify(series["baseline"][name], series["canary"][name], allowed)
        results.append((name, label, ratio, critical))
        print(
            f"  {name:22s} baseline={mean(series['baseline'][name]):.4f} "
            f"canary={mean(series['canary'][name]):.4f} ratio={ratio:.2f} -> {label}{' (critical)' if critical else ''}"
        )
    score = 0 if any(c and lab == "High" for _, lab, _, c in results) else round(
        100 * sum(lab == "Pass" for _, lab, _, _ in results) / len(results)
    )
    verdict = "PASS" if score >= PASS else "MARGINAL" if score >= MARGINAL else "FAIL"
    print(f"  score={score} -> {verdict}")
    return verdict


def main(candidate: str) -> int:
    print(f"candidate {candidate}: setWeight 5% canary + 5% baseline, {INTERVALS} intervals x {PER_INTERVAL} requests")
    s = serve(candidate)
    fleet = [
        sum(s[p]["error_rate"][i] * SPLIT[p] for p in SPLIT) for i in range(INTERVALS)
    ]
    print(f"  fleet-wide error rate (what a whole-service alert sees): {mean(fleet):.4f}")
    verdict = judge(s)
    print("  action:", "promote to next step" if verdict == "PASS" else "abort, set canary weight to 0 (rollback)")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
