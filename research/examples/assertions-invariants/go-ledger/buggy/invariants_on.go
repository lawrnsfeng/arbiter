//go:build invariants

package ledger

import "fmt"

// checkInvariants panics on a broken invariant: a programmer error, not an operating error (TigerBeetle style).
func checkInvariants(l *Ledger) {
	var sum int64
	for _, v := range l.Balances {
		sum += v
	}
	if sum != l.Total {
		panic(fmt.Sprintf("invariant MoneyConserved broken: sum of balances %d != total %d", sum, l.Total))
	}
}
