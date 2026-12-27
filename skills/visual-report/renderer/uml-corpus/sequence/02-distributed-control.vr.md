# How does pricing run when each object does its own part?

Distributed control, the second situation of UML Distilled ch. 4: the Order delegates to each line, the line to its product, and the customer calls back into the Order. Shows deep nesting of synchronous calls and their replies (UML 2.5.1 §17.4.4), recursion as a self call made while the lifeline is already active, so the execution specifications stack one step right per level (§17.2.4), and a callback into an active lifeline that nests the same way.

@sequence id=seq-distributed-pricing title="calculatePrice, distributed"
| actor o | :Order |
| actor l | :OrderLine |
| actor p | :Product |
| actor c | :Customer |
| * > o | calculatePrice() |
| o > l | calculatePrice() |
| l > p | getPrice(quantity) |
| p > p | priceFor(tier) |
| p > p | priceFor(tier - 1) |
| p > p | base | return |
| p > p | price | return |
| p > l | price | return |
| l > o | lineTotal | return |
| o > c | getDiscountedValue(order) |
| c > o | getBaseValue() |
| o > c | baseValue | return |
| c > o | discounted = 95.00 | return |
