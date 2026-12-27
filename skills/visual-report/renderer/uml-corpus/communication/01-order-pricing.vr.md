# How does an order work out its price, message by message?

A communication diagram (UML 2.5.1 §17.9; Distilled ch. 12). Lifelines named name:Type are joined by links. Each message is an arrow beside its link with a nested decimal sequence number (1, 1.1, 1.1.1, 1.2, 2). Iteration *[i=1..n] runs over the order lines, and return values read x := op(). One self link carries a call to itself, an asynchronous reply has an open head, and one link is «local».

@communication id=comm-pricing title="Pricing an order"
| lifeline clerk | :Sales Clerk | actor |
| lifeline order | :Order |
| lifeline line | line[i]:Order Line |
| lifeline product | :Product |
| lifeline customer | :Customer |
| lifeline policy | :Discount Policy |
| clerk > order | 1 | total := price() |
| order > line | 1.1 | sub := price() | *[i=1..n] |
| line > product | 1.1.1 | p := unitPrice() |
| order > customer | 1.2 | tier := tier() |
| order > policy | 1.3 | d := discount(tier, total) |
| policy > customer | 1.3.1 | years := loyalty() |
| order > order | 1.4 | applyDiscount(d) |
| order > clerk | 2 | priced(total) | | async |
| order -- policy | «local» |
