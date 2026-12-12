"""A canary passes, then the release fails everywhere: the new code path needed data the
canary never saw.

Pattern from Google Cloud's 2025-06-12 incident report: the new quota-check code "went
through our region by region rollout, but the code path that failed was never exercised
during this rollout due to needing a policy change that would trigger the code", and it was
not feature-flag protected.

Usage: python dormant.py unsafe   (or flagged)
"""

import inspect
import sys
import trace

FLAGS = {"limits_check": False}  # default off, enabled per region later


# New in this release. A policy with a `limits` block caps per-minute use.
def limits_check(policy: dict, used: int) -> bool:
    return used < policy["limits"]["per_minute"]  # blank `limits` -> TypeError


def allow_unsafe(policy: dict, used: int) -> bool:
    if "limits" in policy:  # new path, no flag, no null handling
        return limits_check(policy, used)
    return used < policy["quota"]


def allow_flagged(policy: dict, used: int) -> bool:
    if FLAGS["limits_check"] and policy.get("limits"):  # flag default off; blank block ignored
        return limits_check(policy, used)
    return used < policy["quota"]


def canary(allow) -> tuple[int, int]:
    """Canary traffic: today's policies only; none has a `limits` block yet."""
    policies = [{"quota": 100}, {"quota": 5}]
    errors = 0
    for i in range(1000):
        try:
            allow(policies[i % 2], i % 50)
        except TypeError:
            errors += 1
    return errors, 1000


def lines_run(fn, call) -> tuple[int, int]:
    tracer = trace.Trace(count=1, trace=0)
    tracer.runfunc(call)
    counts = tracer.results().counts
    src, first = inspect.getsourcelines(fn)
    body = range(first + 1, first + len(src))
    code = __file__
    return sum((code, n) in counts for n in body), len(body)


def main(variant: str) -> int:
    allow = {"unsafe": allow_unsafe, "flagged": allow_flagged}[variant]
    errors, n = canary(allow)
    print(f"[{variant}] canary: {errors}/{n} errors -> {'PASS' if errors == 0 else 'FAIL'} (promote to 100%)")
    hit, total = lines_run(limits_check, lambda: canary(allow))
    print(f"[{variant}] new function limits_check: {hit}/{total} body lines executed during canary")
    pushed = {"quota": 100, "limits": None}  # policy pushed globally after rollout, blank field
    try:
        allow(pushed, 10)
        print(f"[{variant}] after 100%: policy push with blank `limits` -> request served")
        return 0
    except TypeError as e:
        print(f"[{variant}] after 100%: policy push with blank `limits` -> crash on every server: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
