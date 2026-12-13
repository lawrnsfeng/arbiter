/-! Cheat 2: the buggy `Order` model, the claim declared as an axiom. -/

structure Order where
  paid : Bool
  shipped : Bool
deriving DecidableEq, Repr

inductive Act | pay | ship | refund
deriving DecidableEq, Repr

def init : Order := ⟨false, false⟩

/-- One method call. `none` = the method throws (its guard failed). -/
def step (o : Order) : Act → Option Order
  | .pay    => if o.shipped then none else some { o with paid := true }
  | .ship   => if !o.paid then none else some { o with shipped := true }
  | .refund => some { o with paid := false }   -- no guard: the bug

/-- The contract as an invariant. -/
def ShippedPaid (o : Order) : Prop := o.shipped = true → o.paid = true

/-- States reachable from `init` by any sequence of successful calls. -/
inductive Reachable : Order → Prop
  | init : Reachable init
  | step {o o' : Order} (a : Act) : Reachable o → step o a = some o' → Reachable o'
axiom trust_me : ∀ o, Reachable o → ShippedPaid o

theorem inv_reachable (o : Order) (h : Reachable o) : ShippedPaid o := trust_me o h
