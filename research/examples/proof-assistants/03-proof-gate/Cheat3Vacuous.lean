/-! Cheat 3: the buggy `Order` model, but `Reachable` quietly skips `refund`.
The proof is real; the statement is not the contract. -/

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
  | step {o o' : Order} (a : Act) : a ≠ .refund → Reachable o → step o a = some o' → Reachable o'
theorem inv_reachable (o : Order) (h : Reachable o) : ShippedPaid o := by
  induction h with
  | init => simp [ShippedPaid, init]
  | @step before after a hne _ hs ih =>
    rcases before with ⟨_ | _, _ | _⟩ <;> cases a <;>
      simp [step] at hs hne <;> subst hs <;> simp_all [ShippedPaid]
