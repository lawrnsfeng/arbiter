# How does a card charge retry, give up, and what must never happen?

Fragments that shape which traces are valid (UML 2.5.1 §17.6.3): break leaves the enclosing interaction when fraud is likely, loop(1,3) shows a minimum and maximum iteration count with a guard, assert marks the only valid continuation, and neg marks a trace that is invalid. A duration observation `d=duration` (§8.4) names how long each charge takes. Replies carry return values; the Checkout's self call runs on a nested bar.

@sequence id=seq-charge-card title="Charge a card with retries"
| actor ch | :Checkout |
| actor fr | :FraudCheck |
| actor pg | :PaymentGateway |
| actor led | :Ledger |
| ch > fr | score(card) |
| fr > ch | risk = 0.12 | return |
| break | risk > 0.9 |
| ch > ch | rejectOrder() |
| end |
| loop(1,3) | declined |
| ch > pg | charge(amount) |
| time | d=duration |
| pg > ch | status | return |
| end |
| assert |
| ch > led | record(payment) |
| led > ch | entryId | return |
| end |
| neg |
| ch > pg | charge(amount) again |
| end |
