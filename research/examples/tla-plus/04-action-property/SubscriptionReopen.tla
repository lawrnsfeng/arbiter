---- MODULE SubscriptionReopen ----
\* Contract: "a cancelled subscription never becomes active again".
\* That is a rule about steps over time, not about one state, so it is written as
\* an action property and as a temporal property instead of a state invariant.
VARIABLE status

Init == status = "trial"

Activate == status = "trial" /\ status' = "active"   \* if (status !== "trial") throw
Cancel   == status' = "cancelled"
Resume   == status # "cancelled" /\ status' = "active"  \* the fix

Reopen   == status = "cancelled" /\ status' = "trial"  \* a later change: reopen() resets to trial
Next == Activate \/ Cancel \/ Resume \/ Reopen
Spec == Init /\ [][Next]_status

TypeOK == status \in {"trial", "active", "cancelled"}

\* one step: from cancelled the next value is never active
NoDirectReactivation == [][status = "cancelled" => status' # "active"]_status
\* any number of steps: once cancelled, always not active
NeverActiveAgain == [](status = "cancelled" => [](status # "active"))
====
