# Which steps of shipping an order run at the same time?

Concurrent threads in a communication diagram (UML 2.5.1 §17.9.4). Messages 1a and 1b start two threads from one sender, each with its own nested steps (1a.1, 1b.1). Guards [stock ok] and [paid] decide whether a message is sent. A parallel iteration *||[p=1..n] sends one message to every parcel at once (Distilled ch. 12).

@communication id=comm-shipping title="Shipping an order"
| lifeline disp | :Dispatcher |
| lifeline wh | :Warehouse |
| lifeline bill | :Billing |
| lifeline parcel | p:Parcel |
| lifeline carrier | :Carrier Gateway |
| lifeline mail | :Mailer |
| disp > wh | 1a | reserve(order) |
| disp > bill | 1b | invoice(order) |
| wh > parcel | 1a.1 | pack() | *\|\|[p=1..n] |
| wh > carrier | 1a.2 | label := book(parcels) | [stock ok] |
| bill > mail | 1b.1 | sendInvoice() | [paid] |
| carrier > disp | 2 | booked(label) | | async |
| disp > mail | 3 | notifyShipped() | | async |
