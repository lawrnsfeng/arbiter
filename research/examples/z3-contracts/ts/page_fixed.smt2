; pageBoundsFixed from page.ts, hand-translated. Integers only: the @pre restricts inputs to integers.
(declare-const page Int)
(declare-const size Int)
(declare-const total Int)
(define-fun start () Int (ite (< (* (- page 1) size) total) (* (- page 1) size) total))   ; Math.min((page - 1) * size, total)
(define-fun end_ () Int (+ start size))
(define-fun ret1 () Int (ite (< end_ total) end_ total))   ; Math.min(end, total)
; @pre
(assert (and (>= page 1) (>= size 1) (>= total 0)))
; not @post: is there an input that breaks the contract?
(assert (not (and (<= 0 start) (<= start ret1) (<= ret1 total) (<= (- ret1 start) size))))
(check-sat)

