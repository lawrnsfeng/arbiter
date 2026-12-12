; step case: if count >= 0 now and one call happens, is count >= 0 after?
(declare-const c0 Int)
(declare-const c1 Int)
(assert (>= c0 0))
(assert (or (= c1 (+ c0 1))                    ; inc
            (and (> c0 0) (= c1 (- c0 1)))      ; dec, guarded
            (= c1 c0)))                         ; nothing
(assert (not (>= c1 0)))                         ; look for a way to break it
(check-sat)
