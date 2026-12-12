---- MODULE Seats ----
\* PlusCal model of Seats.book(): check, then await charge(), then decrement.
\* Each label is one atomic step; the await between Check and Commit is a label boundary.
EXTENDS Integers

(* --algorithm seats
variables left = 1;

define
  NeverOversold == left >= 0
end define;

process buyer \in {"a", "b"}
begin
  Check:
    if left = 0 then goto Done end if;   \* if (this.left === 0) throw
  Charge:
    skip;                                \* await this.pay.charge()
  Commit:
    left := left - 1;                    \* this.left -= 1
end process;
end algorithm; *)

\* BEGIN TRANSLATION
VARIABLES pc, left

(* define statement *)
NeverOversold == left >= 0


vars == << pc, left >>

ProcSet == ({"a", "b"})

Init == (* Global variables *)
        /\ left = 1
        /\ pc = [self \in ProcSet |-> "Check"]

Check(self) == /\ pc[self] = "Check"
               /\ IF left = 0
                     THEN /\ pc' = [pc EXCEPT ![self] = "Done"]
                     ELSE /\ pc' = [pc EXCEPT ![self] = "Charge"]
               /\ left' = left

Charge(self) == /\ pc[self] = "Charge"
                /\ TRUE
                /\ pc' = [pc EXCEPT ![self] = "Commit"]
                /\ left' = left

Commit(self) == /\ pc[self] = "Commit"
                /\ left' = left - 1
                /\ pc' = [pc EXCEPT ![self] = "Done"]

buyer(self) == Check(self) \/ Charge(self) \/ Commit(self)

(* Allow infinite stuttering to prevent deadlock on termination. *)
Terminating == /\ \A self \in ProcSet: pc[self] = "Done"
               /\ UNCHANGED vars

Next == (\E self \in {"a", "b"}: buyer(self))
           \/ Terminating

Spec == Init /\ [][Next]_vars

Termination == <>(\A self \in ProcSet: pc[self] = "Done")

\* END TRANSLATION
====
