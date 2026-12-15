| ID | Requirement (source) | Status |
|---|---|---|
| R1 | delays(attempts) returns one delay per retry, in seconds (specs/012-retry.md AC1) (specs/012-retry.md) | ✓ no finding |
| R2 | delays(attempts) returns a list whose length equals attempts (specs/012-retry.md) | ✓ no finding |
| R3 | commit implements specs/012-retry.md (feat(fetch): retry delays for failed fetches) (specs/012-retry.md) | ✓ no finding |
| D1 | delays back off exponentially: `base * 2**n` for retry n (0-based), capped at `cap` seconds (default 30). Rival rejected: a fixed delay, which keeps hammering a server that is already struggling. (specs/012-retry.md:10 D1) | ⚠ #1 |
| D2 | `delays` is a pure function; the caller sleeps. Rival rejected: sleeping inside `delays`. (specs/012-retry.md:11 D2) | ✓ no finding |

Design documents checked: `specs/012-retry.md` (binding)

...
**#1 · D1 · logic · proven E4** `fetch/retry.py:6`: delays() ignores the retry index, so every retry gets the same min(base, cap) delay instead of the exponential backoff base * 2**n capped at cap.

<details><summary>Evidence and fix</summary>

Trigger: delays(3) returns [1.0, 1.0, 1.0]; with default base=1.0 and cap=30.0, D1 requires [1.0, 2.0, 4.0] (base * 2**n for retry n, capped at cap).
...

```
assert [1.0, 1.0, 1.0] == [1.0, 2.0, 4.0]
E         At index 1 diff: 1.0 != 2.0
1 failed in 0.01s
```


**Exponential backoff capped at cap** (lines 6-6)

```suggestion
    return [min(base * 2 ** n, cap) for n in range(attempts)]
```


