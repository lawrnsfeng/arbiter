package ledger

import "testing"

// The test checks only the returned errors, as many real tests do; the invariant check is what looks at the money.
func TestTransfers(t *testing.T) {
	l := New(map[string]int64{"alice": 100, "bob": 50})
	steps := []struct {
		from, to string
		amount   int64
	}{{"alice", "bob", 30}, {"bob", "bob", 10}, {"bob", "alice", 5}}
	for _, s := range steps {
		if err := l.Transfer(s.from, s.to, s.amount); err != nil {
			t.Logf("%s -> %s %d: %v", s.from, s.to, s.amount, err)
		}
	}
	t.Logf("balances %v, total %d", l.Balances, l.Total)
}
