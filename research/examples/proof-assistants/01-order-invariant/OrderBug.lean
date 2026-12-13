/-! Model of `order.ts` (the arbiter state-gate `Order` fixture) with the
unguarded `refund()`. Contract from the module comment:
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
  | .refund => some { o with paid := false }   -- no guard: the bug

/-- The contract as an invariant. -/
def ShippedPaid (o : Order) : Prop := o.shipped = true → o.paid = true

/-- States reachable from `init` by any sequence of successful calls. -/
inductive Reachable : Order → Prop
  | init : Reachable init
  | step {o o' : Order} (a : Act) : Reachable o → step o a = some o' → Reachable o'

/-- Attempted proof: the invariant holds in every reachable state. Lean rejects it. -/
theorem inv_reachable (o : Order) (h : Reachable o) : ShippedPaid o := by
  induction h with
  | init => simp [ShippedPaid, init]
  | @step before after a _ hs ih =>
    -- split on the previous state's two booleans and on the method called
    rcases before with ⟨_ | _, _ | _⟩ <;> cases a <;>
      simp [step] at hs <;> subst hs <;> simp_all [ShippedPaid]

/-- The counterexample, also checked by Lean: pay → ship → refund. -/
theorem refund_breaks_contract : ∃ o, Reachable o ∧ ¬ ShippedPaid o := by
  refine ⟨⟨false, true⟩, ?_, by simp [ShippedPaid]⟩
  have h1 : Reachable ⟨true, false⟩ := .step .pay .init (by decide)
  have h2 : Reachable ⟨true, true⟩ := .step .ship h1 (by decide)
  exact .step .refund h2 (by decide)

#print axioms refund_breaks_contract
