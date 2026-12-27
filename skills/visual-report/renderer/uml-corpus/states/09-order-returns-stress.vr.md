# Can one diagram hold an order's whole life, returns and refunds included, at the size budget?

A stress case at the soft budget: 15 elements and 20 transitions. It holds a choice after authorisation, a self transition with two triggers, time and change events, and a guarded self transition. A state list `Paid, Shipped` stands for both states as one transition source (UML 2.5.1 §14.2.4.4.3). A composite is entered by default and left from a substate and from its border. UML Distilled ch. 10.

@states id=order-returns title="An order from cart to refund"
| initial i |
| state cart | Shopping cart |
| state placed | Placed |
| choice auth |
| state paid | Paid |
| state shipped | Shipped |
| state paid-shipped | Paid, Shipped |
| state delivered | Delivered |
| state returning | Return in progress |
| initial r0 | | returning |
| state inspecting | Inspecting item | returning |
| state refunding | Refunding | returning |
| state cancelled | Cancelled |
| final done |
| note why | A state list: fraud found in either state voids the order. | paid-shipped |
| i --> cart |
| cart --> cart | add(item), remove(item) |
| cart --> placed | place [stock ok] |
| placed --> auth | authorise(card) |
| auth --> paid | [approved] |
| auth --> placed | [declined] / notify |
| auth --> cancelled | [else] |
| placed --> cancelled | after(24 h) |
| paid --> shipped | dispatch(carrier) |
| paid-shipped --> cancelled | fraud found / void |
| shipped --> delivered | when(tracked delivered) |
| delivered --> returning | return(item) [≤ 30 days] |
| r0 --> inspecting |
| inspecting --> refunding | approve [intact] |
| inspecting --> delivered | reject / ship back |
| refunding --> refunding | retry [attempts < 3] |
| refunding --> done | refunded(amt) |
| returning --> delivered | withdraw |
| delivered --> done | after(30 days) |
| cancelled --> done |
