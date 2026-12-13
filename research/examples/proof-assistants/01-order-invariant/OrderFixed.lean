/-! Model of `order.ts` (the arbiter state-gate `Order` fixture) with the
guarded `refund()` (the fix). Contract from the module comment:
"a shipped order is always paid". -/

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
  | .refund => if o.shipped then none else some { o with paid := false }  -- the fix

/-- The contract as an invariant. -/
def ShippedPaid (o : Order) : Prop := o.shipped = true → o.paid = true

/-- States reachable from `init` by any sequence of successful calls. -/
inductive Reachable : Order → Prop
  | init : Reachable init
  | step {o o' : Order} (a : Act) : Reachable o → step o a = some o' → Reachable o'

/-- The invariant holds in every reachable state. Lean accepts it. -/
theorem inv_reachable (o : Order) (h : Reachable o) : ShippedPaid o := by
  induction h with
  | init => simp [ShippedPaid, init]
  | @step before after a _ hs ih =>
    -- split on the previous state's two booleans and on the method called
    rcases before with ⟨_ | _, _ | _⟩ <;> cases a <;>
      simp [step] at hs <;> subst hs <;> simp_all [ShippedPaid]

#print axioms inv_reachable
