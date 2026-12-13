; base: from s = 10, can 1 step break it?
(declare-const s0 Int)
(declare-const s1 Int)
(assert (= s0 10))
(assert (or (and (> s0 0) (= s1 (- s0 1))) (= s1 (+ s0 1)) (= s1 s0)))
(assert (not (and (<= 0 s1) (<= s1 10))))
(check-sat)
(get-model)
