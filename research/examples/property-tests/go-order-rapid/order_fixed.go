//go:build fixed

// Package order is the Go twin of seeded case 09. Contract: a shipped order is always paid.
package order

import "errors"

type Order struct{ Paid, Shipped bool }

func (o *Order) Pay() error {
	if o.Shipped {
		return errors.New("already shipped")
	}
	o.Paid = true
	return nil
}

func (o *Order) Ship() error {
	if !o.Paid {
		return errors.New("unpaid")
	}
	o.Shipped = true
	return nil
}

// Refund is guarded, as in seeded case 09.
func (o *Order) Refund() error {
	if o.Shipped {
		return errors.New("already shipped")
	}
	o.Paid = false
	return nil
}

// refundGuarded says which state-gate machine the test follows: 08 (false) or 09 (true).
const refundGuarded = true
