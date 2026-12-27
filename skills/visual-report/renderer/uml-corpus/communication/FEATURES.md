# @communication: notation coverage

Every notation element of UML 2.5.1 communication diagrams (§17.9 and the communication rows of Annex B)
and every situation *UML Distilled* ch. 12 draws, with the corpus case that shows it.

| Element | UML 2.5.1 | Case |
|---|---|---|
| Lifeline box `name:Type` | §17.3.4, §17.9.3 | 02-concurrent-shipping |
| Anonymous lifeline `:Type` | §17.3.4 | 01-order-pricing |
| Lifeline with a selector `line[i]:Type` | §17.3.4 | 01-order-pricing |
| Actor lifeline as a stick figure | §17.3.4 | 01-order-pricing, 04-self-and-actor, 05-stress-booking |
| Link between lifelines | §17.9.3, Fig. 17.25 | 01-order-pricing |
| Link with a role name | §17.9.3 | 03-payment-flat |
| Link with a keyword («local», «parameter») | Distilled ch. 12 | 01-order-pricing, 04-self-and-actor |
| Link without messages | §17.9.3 | 04-self-and-actor |
| Self link (message to itself) | §17.9.3 | 01-order-pricing, 04-self-and-actor, 05-stress-booking |
| Message arrow beside its link, pointing at the receiver | §17.9.4, Fig. 17.25 | 01-order-pricing |
| Synchronous call (filled head) | §17.4.4 | 01-order-pricing |
| Asynchronous signal (open head) | §17.4.4 | 01-order-pricing, 02-concurrent-shipping, 05-stress-booking |
| Messages in both directions on one link | §17.9.4 | 01-order-pricing, 03-payment-flat |
| Several messages in one direction under one arrow, in number order | §17.9.4 | 03-payment-flat |
| Nested decimal sequence numbers (1, 1.1, 1.1.1, 2) | §17.9.4 | 01-order-pricing, 05-stress-booking |
| Flat sequence numbers (1, 2, 3) | Distilled ch. 12 | 03-payment-flat |
| Concurrent threads (1a, 1b, 1a.1) | §17.9.4 | 02-concurrent-shipping, 05-stress-booking |
| Guard `[condition]` | §17.9.4 | 02-concurrent-shipping, 04-self-and-actor, 05-stress-booking |
| Iteration `*[i=1..n]` | §17.9.4 | 01-order-pricing, 04-self-and-actor, 05-stress-booking |
| Parallel iteration `*||[...]` | §17.9.4 | 02-concurrent-shipping |
| Return value assignment `x := op()` | §17.4.4 | 01-order-pricing, 03-payment-flat |
| Arguments in a message | §17.4.4 | 03-payment-flat |
| A diagram at the message budget | renderer budgets | 05-stress-booking |
| Diagram frame with the `sd` heading | §17.9.3 | out of scope: the figure caption names the interaction; a frame inside the figure repeats it |
| Reply messages drawn as arrows | §17.9.4 | out of scope: communication diagrams carry the reply as a return value (`x := op()`) |
| Predecessor lists (`A3,B4/ C3.1`) | UML 1.x | out of scope: removed from the UML 2 sequence-expression grammar |
| Multi-object (stacked boxes) | UML 1.x | out of scope: UML 2 writes a collection as a selector, `line[i]:Order Line` |
| Lifeline decomposition (`ref`) | §17.3.4 | out of scope: a sequence diagram concern (@sequence) |
