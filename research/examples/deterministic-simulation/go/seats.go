// Package seats holds the check-then-act Seats.Book: the lock is released while the payment is charged.
package seats

import (
	"errors"
	"sync"
)

var ErrSoldOut = errors.New("sold out")

type Seats struct {
	mu     sync.Mutex
	Left   int
	Charge func(buyer int) error
}

// Book checks under the lock, charges without it, then takes the seat. Another Book can pass the
// same check while Charge runs. Every access to Left holds mu, so this is not a data race.
func (s *Seats) Book(buyer int) error {
	s.mu.Lock()
	free := s.Left > 0
	s.mu.Unlock()
	if !free {
		return ErrSoldOut
	}
	if err := s.Charge(buyer); err != nil {
		return err
	}
	s.mu.Lock()
	s.Left--
	s.mu.Unlock()
	return nil
}

// BookFixed takes the seat before charging and gives it back if the charge fails.
func (s *Seats) BookFixed(buyer int) error {
	s.mu.Lock()
	if s.Left == 0 {
		s.mu.Unlock()
		return ErrSoldOut
	}
	s.Left--
	s.mu.Unlock()
	if err := s.Charge(buyer); err != nil {
		s.mu.Lock()
		s.Left++
		s.mu.Unlock()
		return err
	}
	return nil
}
