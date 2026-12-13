// Package ledger moves money between accounts.
// Contract: a transfer never creates or destroys money; the sum of all balances stays equal to Total.
package ledger

import "errors"

var ErrInsufficient = errors.New("insufficient funds")

type Ledger struct {
	Balances map[string]int64
	Total    int64
}

func New(b map[string]int64) *Ledger {
	l := &Ledger{Balances: b}
	for _, v := range b {
		l.Total += v
	}
	return l
}

func (l *Ledger) Transfer(from, to string, amount int64) error {
	if amount <= 0 {
		return errors.New("amount must be positive") // operating error: returned to the caller
	}
	if from == to {
		return errors.New("cannot transfer to the same account")
	}
	f, t := l.Balances[from], l.Balances[to]
	if f < amount {
		return ErrInsufficient
	}
	l.Balances[from] = f - amount
	l.Balances[to] = t + amount
	checkInvariants(l)
	return nil
}
