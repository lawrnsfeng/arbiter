# Which refund messages count, and in what order must they happen?

Ordering and filtering operators (UML 2.5.1 §17.6.3): ignore lists messages that may appear anywhere without changing the meaning (heartbeats), consider lists the only messages that matter, strict forces its operands to run in order across lifelines, and seq is weak sequencing (order kept per lifeline only). Operands of strict and seq are split by dashed separators; the stick figure is the support agent.

@sequence id=seq-audit-refund title="Audit a refund"
| actor sup | Support | actor |
| actor rs | :RefundService |
| actor led | :Ledger |
| actor aud | :AuditLog |
| actor mon | :Monitor |
| ignore | heartbeat, ping |
| sup > rs | refund(order) |
| strict |
| rs > led | debit(amount) |
| else |
| rs > aud | log(debit) | async |
| end |
| rs > sup | done | return |
| end |
| consider | alert |
| seq |
| mon > aud | read() |
| aud > mon | entries | return |
| else |
| mon > sup | alert | async |
| end |
| end |
