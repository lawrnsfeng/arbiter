# What runs in parallel once a customer checks out?

Asynchronous messages and concurrency (UML Distilled ch. 4, synchronous and asynchronous calls): an actor shown as a stick figure (UML 2.5.1 §18.1.4), asynchronous signals with open arrowheads (§17.4.4), a par fragment whose three operands run in any interleaving (§17.6.3 par), a critical region that must not be interleaved (§17.6.3 critical), and a lost message whose receiver is unknown (§17.4.3, MessageKind lost).

@sequence id=seq-fulfil title="Fulfil a paid order"
| actor c | Customer | actor |
| actor shop | :Shop |
| actor wh | :Warehouse |
| actor bill | :Billing |
| actor mail | :Mailer |
| c > shop | checkout(cart) |
| par |
| shop > wh | reserve(items) | async |
| wh > shop | reserved | async |
| else |
| shop > bill | invoice(order) | async |
| else |
| shop > mail | sendReceipt() | async |
| mail > * | receipt email | async |
| end |
| critical |
| shop > wh | decrementStock() |
| wh > shop | ok | return |
| end |
| shop > c | order number | return |
