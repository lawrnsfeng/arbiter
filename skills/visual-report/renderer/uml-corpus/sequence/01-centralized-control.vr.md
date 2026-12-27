# How does one Order price itself when it drives every step?

Centralized control, the first situation of UML Distilled ch. 4: one Order asks each line for its parts and computes everything itself. Shows a found message (UML 2.5.1 §17.4.3, MessageKind found) starting the interaction, lifelines written `name:Type` and with a selector `line[i]:OrderLine` (§17.3.4), synchronous calls answered by replies that carry return values (§17.4.4), self calls whose execution specifications nest on the Order (§17.2.4), and a loop combined fragment with a guard (§17.6.3).

@sequence id=seq-central-pricing title="calculatePrice, centralized"
| actor o | order:Order |
| actor l | line[i]:OrderLine |
| actor p | :Product |
| actor c | :Customer |
| * > o | calculatePrice() |
| loop | for each line |
| o > l | getQuantity() |
| l > o | qty | return |
| o > l | getProduct() |
| l > o | product | return |
| o > p | getPricingDetails() |
| p > o | details | return |
| o > o | calculateBasePrice() |
| end |
| o > o | calculateDiscounts() |
| o > c | getDiscountInfo() |
| c > o | discount = 0.05 | return |
| o > o | discounts | return |
