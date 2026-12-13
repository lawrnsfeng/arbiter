package seats

import (
	"errors"
	"flag"
	"fmt"
	"math/rand/v2"
	"sync"
	"testing"
	"testing/synctest"
	"time"
)

var (
	seed  = flag.Uint64("seed", 0, "replay one seed; 0 searches seeds 1..-seeds")
	seeds = flag.Uint64("seeds", 1000, "number of seeds to search")
	fixed = flag.Bool("fixed", false, "test BookFixed instead of Book")
)

var errDeclined = errors.New("declined")

// simulate runs 3 buyers against 1 seat inside a synctest bubble. The seed picks each buyer's
// arrival time, its charge latency and whether the charge is declined. Time is fake: the bubble
// jumps to the next timer when every goroutine is blocked, so the simulated milliseconds cost nothing.
func simulate(t *testing.T, seed uint64) (left, sold int, log []string) {
	synctest.Test(t, func(t *testing.T) {
		rng := rand.New(rand.NewPCG(seed, 0))
		type plan struct {
			arrive, latency time.Duration
			declined        bool
		}
		plans := make([]plan, 3)
		for i := range plans { // draw every random choice up front, in a fixed order
			plans[i] = plan{
				arrive:   time.Duration(rng.IntN(50)) * time.Millisecond,
				latency:  time.Duration(1+rng.IntN(50)) * time.Millisecond,
				declined: rng.IntN(4) == 0,
			}
		}
		start := time.Now()
		var mu sync.Mutex
		note := func(format string, a ...any) {
			mu.Lock()
			log = append(log, fmt.Sprintf("%6v ", time.Since(start))+fmt.Sprintf(format, a...))
			mu.Unlock()
		}
		s := &Seats{Left: 1, Charge: func(b int) error {
			note("buyer %d passed the check, charging", b)
			time.Sleep(plans[b].latency)
			if plans[b].declined {
				return errDeclined
			}
			return nil
		}}
		book := s.Book
		if *fixed {
			book = s.BookFixed
		}
		var wg sync.WaitGroup
		for b := range plans {
			wg.Go(func() {
				time.Sleep(plans[b].arrive)
				err := book(b)
				mu.Lock()
				if err == nil {
					sold++
				}
				mu.Unlock()
				s.mu.Lock()
				left := s.Left
				s.mu.Unlock()
				note("buyer %d done: %v (left=%d)", b, err, left)
			})
		}
		wg.Wait()
		left = s.Left
	})
	return left, sold, log
}

// Contract: a seat is never sold twice and never lost: left >= 0 and left + sold == 1.
func TestSeatsSimulation(t *testing.T) {
	try := []uint64{*seed}
	if *seed == 0 {
		try = try[:0]
		for s := uint64(1); s <= *seeds; s++ {
			try = append(try, s)
		}
	}
	bad := 0
	for _, s := range try {
		left, sold, log := simulate(t, s)
		if left >= 0 && left+sold == 1 {
			continue
		}
		bad++
		if bad == 1 {
			t.Errorf("seed %d breaks the seat contract: left=%d sold=%d; replay: go test -run TestSeatsSimulation -seed %d", s, left, sold, s)
			for _, l := range log {
				t.Log(l)
			}
		}
	}
	t.Logf("%d of %d seeds break the seat contract", bad, len(try))
}
