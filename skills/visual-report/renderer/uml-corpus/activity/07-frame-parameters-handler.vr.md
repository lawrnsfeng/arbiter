# What does the Process Order activity take in, give back and do when payment fails?

The activity frame (UML 2.5.1 §15.2.4, Fig. 15.22; Distilled ch. 11 "Decomposing an Action") is a rounded box named after the activity; activity parameter nodes straddle its border, the input on top and the output at the bottom (§15.4.4, Fig. 15.56). A «precondition» note states what must hold first. The call behavior action shows the rake (§16.3.4, Fig. 16.15); a call operation action names its operation as (Class::operation) (Fig. 16.17), and a value pin feeds a constant, currency = EUR (§16.2.4). An exception handler (§15.5.4, Fig. 15.62) catches PaymentDeclined from the protected action and hands it, along the lightning edge, to the typed input pin of the handler body.

@activity id=process title="Process Order as a framed activity" name="Process Order"
| param order | order : Order | in |
| param result | receipt : Receipt | out |
| action validate | Validate order (Order::validate) |
| pin validate-in | validate | in | order |
| call charge | Charge payment |
| pin charge-cur | charge | in | currency = EUR |
| action declined | Record failed charge |
| action receipt | Make receipt |
| pin receipt-out | receipt | out | receipt |
| flowfinal fail |
| order --> validate-in |
| validate --> charge |
| charge --> receipt |
| charge !~> declined | PaymentDeclined |
| declined --> fail |
| receipt-out --> result |
| note pre | «precondition» the order has at least one line | validate |
