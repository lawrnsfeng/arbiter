; which inputs reach the "free shipping" branch?
; if (total >= 50 && !member && total - coupon < 0) ...
(declare-const total Int)
(declare-const coupon Int)
(declare-const member Bool)
(assert (>= total 50))
(assert (not member))
(assert (>= coupon 0))
(assert (< (- total coupon) 0))
(check-sat)
(get-model)
