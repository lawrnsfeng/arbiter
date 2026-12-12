package order

import (
	"testing"

	"pgregory.net/rapid"
)

// One rapid action per action of the state gate's Order machine (tests/test_statecheck.py order()).
// The model is two booleans; each action checks its guard on the model, calls the code, applies the
// effect to the model, and compares. ShippedPaid is checked after every step.
func TestOrderMachine(t *testing.T) {
	rapid.Check(t, func(t *rapid.T) {
		o := &Order{}
		paid, shipped := false, false // model state, from the machine's init
		t.Repeat(map[string]func(*rapid.T){
			"pay": func(t *rapid.T) {
				if shipped { // guard: shipped in {false}
					t.Skip("guard")
				}
				if err := o.Pay(); err != nil {
					t.Fatalf("pay: %v", err)
				}
				paid = true
			},
			"ship": func(t *rapid.T) {
				if !paid { // guard: paid in {true}
					t.Skip("guard")
				}
				if err := o.Ship(); err != nil {
					t.Fatalf("ship: %v", err)
				}
				shipped = true
			},
			"refund": func(t *rapid.T) {
				if refundGuarded && shipped { // machine 09: enforced guard shipped in {false}
					if o.Refund() == nil {
						t.Fatalf("refund ran although the order is shipped")
					}
					return
				}
				if err := o.Refund(); err != nil {
					t.Fatalf("refund: %v", err)
				}
				paid = false
			},
			"": func(t *rapid.T) { // runs after every action
				if o.Paid != paid || o.Shipped != shipped {
					t.Fatalf("code %+v != model paid=%v shipped=%v", *o, paid, shipped)
				}
				if o.Shipped && !o.Paid {
					t.Fatalf("ShippedPaid broken (a shipped order is always paid): %+v", *o)
				}
			},
		})
	})
}
