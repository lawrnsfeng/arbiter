---- MODULE SeatsLocked ----
\* The fix: hold one asyncio.Lock / mutex from the check until the decrement.
EXTENDS Integers

(* --algorithm seatslocked
variables left = 1, lock = "free";

define
  NeverOversold == left >= 0
end define;

process buyer \in {"a", "b"}
begin
  Acquire:
    await lock = "free";
    lock := self;
  Check:
    if left = 0 then goto Release end if;
  Charge:
    skip;
  Commit:
    left := left - 1;
  Release:
    lock := "free";
end process;
end algorithm; *)

\* BEGIN TRANSLATION
VARIABLES pc, left, lock

(* define statement *)
NeverOversold == left >= 0


vars == << pc, left, lock >>

ProcSet == ({"a", "b"})

Init == (* Global variables *)
        /\ left = 1
        /\ lock = "free"
        /\ pc = [self \in ProcSet |-> "Acquire"]

Acquire(self) == /\ pc[self] = "Acquire"
                 /\ lock = "free"
                 /\ lock' = self
                 /\ pc' = [pc EXCEPT ![self] = "Check"]
                 /\ left' = left

Check(self) == /\ pc[self] = "Check"
               /\ IF left = 0
                     THEN /\ pc' = [pc EXCEPT ![self] = "Release"]
                     ELSE /\ pc' = [pc EXCEPT ![self] = "Charge"]
               /\ UNCHANGED << left, lock >>

Charge(self) == /\ pc[self] = "Charge"
                /\ TRUE
                /\ pc' = [pc EXCEPT ![self] = "Commit"]
                /\ UNCHANGED << left, lock >>

Commit(self) == /\ pc[self] = "Commit"
                /\ left' = left - 1
                /\ pc' = [pc EXCEPT ![self] = "Release"]
                /\ lock' = lock

Release(self) == /\ pc[self] = "Release"
                 /\ lock' = "free"
                 /\ pc' = [pc EXCEPT ![self] = "Done"]
                 /\ left' = left

buyer(self) == Acquire(self) \/ Check(self) \/ Charge(self) \/ Commit(self)
                  \/ Release(self)

(* Allow infinite stuttering to prevent deadlock on termination. *)
Terminating == /\ \A self \in ProcSet: pc[self] = "Done"
               /\ UNCHANGED vars

Next == (\E self \in {"a", "b"}: buyer(self))
           \/ Terminating

Spec == Init /\ [][Next]_vars

Termination == <>(\A self \in ProcSet: pc[self] = "Done")

\* END TRANSLATION
====
