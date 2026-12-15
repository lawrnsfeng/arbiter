# 012 — retry failed fetches

## Goal
`fetch/retry.py` gives the delays between retries of a failed fetch.

## Acceptance criteria
- AC1: `delays(attempts)` returns one delay per retry, in seconds.

## Decisions
- D1 (owner, 2026-12-01): delays back off exponentially: `base * 2**n` for retry n (0-based), capped at `cap` seconds (default 30). Rival rejected: a fixed delay, which keeps hammering a server that is already struggling.
- D2 (architect): `delays` is a pure function; the caller sleeps. Rival rejected: sleeping inside `delays`.
