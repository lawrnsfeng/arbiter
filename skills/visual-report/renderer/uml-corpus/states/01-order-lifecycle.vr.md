# How does an order run payment and fulfilment side by side, and resume both after a hold?

An orthogonal composite state has two named regions split by a dashed line, each with its own initial pseudostate (UML 2.5.1 §14.2.4.3, §14.2.4.4). A fork resumes both regions: shallow history H in one, deep history H* in the other (§14.2.4.6). A join leaves the composite once both regions finish. Also shown: a self transition on a time event, a deferred event and entry behaviours. UML Distilled ch. 10, concurrent states and history.

@states id=order-lifecycle title="Order lifecycle with payment and fulfilment in parallel"
| initial start |
| state checkout | Checkout |
| checkout | entry / price the cart |
| checkout | apply(code) / recalc discount |
| state held | On hold |
| held | entry / notify customer |
| held | cancel / defer |
| fork rf |
| state open | Open order |
| open | exit / release reservations |
| region payment | payment | open |
| initial p0 | | payment |
| state awaiting | Awaiting payment | payment |
| awaiting | do / poll the gateway |
| state paid | Paid | payment |
| history h1 | | payment |
| region fulfil | fulfilment | open |
| initial f0 | | fulfil |
| state picking | Picking | fulfil |
| state packed | Packed | fulfil |
| deep-history h2 | | fulfil |
| join both |
| state closed | Closed |
| start --> checkout |
| checkout --> open | place [cart not empty] |
| p0 --> awaiting |
| awaiting --> paid | paid(amt) [amt ≥ total] |
| awaiting --> awaiting | after(1 day) / remind |
| f0 --> picking |
| picking --> packed | all picked |
| open --> held | hold |
| held --> rf | resume |
| rf --> h1 |
| rf --> h2 |
| paid --> both |
| packed --> both |
| both --> closed |
