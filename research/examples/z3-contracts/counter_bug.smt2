(declare-const c0 Int)
(declare-const c1 Int)
(assert (>= c0 0))
(assert (or (= c1 (+ c0 1))
            (= c1 (- c0 1))                     ; dec, guard forgotten
            (= c1 c0)))
(assert (not (>= c1 0)))
(check-sat)
(get-model)
