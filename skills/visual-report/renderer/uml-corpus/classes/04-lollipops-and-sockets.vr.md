# Which interfaces does checkout provide, and which does it plug into?

The ball-and-socket notation (UML 2.5.1 §10.4.4): a provided interface as a ball on a solid line from the class, a required interface as a socket, and an assembly where a required socket closes around another class's ball. The same Comparable interface also appears as a box for comparison, with «interface» and realization. UML Distilled ch. 5, Interfaces and Abstract Classes (the lollipop notation, Figures 5.5 and 5.6).

@classes id=sockets title="Checkout and the interfaces it wires"
| class checkout | Checkout |
| op | + pay(in order: Order): Receipt |
| op | + refund(in receipt: Receipt) |
| class ledger | Ledger |
| op | + post(in entry: Entry) |
| class stripe | Stripe Adapter |
| op | + authorize(in amount: Money) |
| class order | Order |
| attr | + placedAt: Instant |
| interface comparable | Comparable |
| op | + compareTo(in other: Object): Integer |
| ledger -() posting | Posting |
| stripe -() gateway | Payment Gateway |
| checkout -( posting |
| checkout -( gateway |
| checkout -( clock | Clock |
| checkout -() refunds | Refunds |
| order ..|> comparable |
