# What happens inside the order when a customer edits a cart?

An actor lifeline drawn as a stick figure starts the interaction (UML 2.5.1 §17.9.3). Two lifelines send messages to themselves on self links. A guard sits on a nested call and an iteration on a self call. A «parameter» link shows an object the caller passed in, and one link carries no message (Distilled ch. 12).

@communication id=comm-cart title="Editing a cart"
| lifeline buyer | :Customer | actor |
| lifeline cart | :Shopping Cart |
| lifeline item | item:Cart Item |
| lifeline stock | :Stock Service |
| lifeline promo | rule:Promotion |
| buyer > cart | 1 | setQuantity(sku, 3) |
| cart > item | 1.1 | update(3) |
| item > stock | 1.1.1 | ok := hold(sku, 3) | [qty > held] |
| item > item | 1.1.2 | recalc() |
| cart > promo | 1.2 | d := discountFor(cart) |
| cart > cart | 1.3 | total := sum() | *[i=1..lines] |
| cart > buyer | 2 | cartChanged(total) | | async |
| cart -- promo | «parameter» |
| item -- promo |
