---- MODULE Order ----
VARIABLES paid, shipped
vars == <<paid, shipped>>
Init == paid \in {"false"} /\ shipped \in {"false"}
pay == shipped \in {"false"} /\ paid' = "true" /\ UNCHANGED <<shipped>>
ship == paid \in {"true"} /\ shipped' = "true" /\ UNCHANGED <<paid>>
refund == shipped \in {"false"} /\ paid' = "false" /\ UNCHANGED <<shipped>>
Next == pay \/ ship \/ refund
Spec == Init /\ [][Next]_vars
TypeOK == paid \in {"false", "true"} /\ shipped \in {"false", "true"}
Inv_ShippedPaid == ~(shipped \in {"true"} /\ paid \in {"false"})
====
