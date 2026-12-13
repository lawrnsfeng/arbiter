---- MODULE OrderFixed ----
\* Hand-written model of src/order.ts (eval/seeded/ts/08-refund-after-ship).
\* Contract quoted in the source: "a shipped order is always paid".
VARIABLES paid, shipped
vars == <<paid, shipped>>

Init == paid = FALSE /\ shipped = FALSE

Pay    == ~shipped /\ paid' = TRUE /\ UNCHANGED shipped   \* if (this.shipped) throw
Ship   == paid /\ shipped' = TRUE /\ UNCHANGED paid       \* if (!this.paid) throw
Refund == ~shipped /\ paid' = FALSE /\ UNCHANGED shipped              \* if (this.shipped) throw  (the fix)

Next == Pay \/ Ship \/ Refund
Spec == Init /\ [][Next]_vars

TypeOK      == paid \in BOOLEAN /\ shipped \in BOOLEAN
ShippedPaid == shipped => paid
====
