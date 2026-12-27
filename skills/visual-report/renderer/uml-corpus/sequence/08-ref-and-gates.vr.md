# How does checkout reuse the stock and payment interactions?

Interaction uses and gates (UML 2.5.1 §17.7 InteractionUse, §17.8 Gate): ref frames span exactly the lifelines they cover, one inside an alt operand and one across the whole diagram; messages enter from a gate on the left edge of the sd frame and leave through gates on the right edge (UML Distilled ch. 4 notes that frames carry the interaction's name in the sd pentagon).

@sequence id=seq-checkout-ref title="Checkout"
| actor ui | :CartPage |
| actor co | :CheckoutService |
| actor inv | :Inventory |
| actor pay | :Payments |
| [ > ui | submit(cart) |
| ui > co | checkout(cart) |
| ref co inv | Reserve stock |
| alt | stock reserved |
| ref co pay | Take payment |
| co > ui | confirmation | return |
| else |
| co > ui | outOfStock(items) | return |
| end |
| co > ] | orderPlaced(id) | async |
| ui > ] | showResult(page) |
| ref | Log checkout |
