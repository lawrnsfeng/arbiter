; invariant: 0 <= s <= 10. Is it inductive?
(declare-const s0 Int)
(declare-const s1 Int)
(assert (and (<= 0 s0) (<= s0 10)))
(assert (or (and (> s0 0) (= s1 (- s0 1)))   ; book
            (and (< s0 10) (= s1 (+ s0 1)))  ; cancel, guarded
            (= s1 s0)))
(assert (not (and (<= 0 s1) (<= s1 10))))
(check-sat)
