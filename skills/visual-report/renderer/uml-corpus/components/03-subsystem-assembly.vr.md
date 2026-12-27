# How do the shop's subsystems plug into each other?

Component wiring across «subsystem» boundaries (UML 2.5.1 §11.6.4 and the «subsystem» standard stereotype of Annex C; Distilled ch. 14): each supplier offers a provided interface as a ball, each client needs it as a socket, and where both meet the socket cups the ball, an assembly connector (Figure 11.45). Components nest inside their subsystem; a «service» stereotype replaces the default keyword; a plain dependency and a note complete the picture.

@components id=shop-sys title="Shop subsystems and their assemblies"
| subsystem sales | Sales |
| component web | Storefront | sales |
| component cart | Shopping Cart | sales |
| component ordering | Ordering | sales |
| interface i-cart | CartAPI | sales |
| subsystem fulfil | Fulfilment |
| component stock | Inventory | fulfil |
| component ship | Shipping | fulfil |
| component pay | «service» Payments |
| interface i-res | Reservation |
| interface i-ship | Dispatch |
| interface i-pay | Payment |
| interface i-order | OrderPlacement | sales |
| note n1 | Ordering is the only client of Fulfilment. |
| web -( i-cart |
| cart -o i-cart |
| web -( i-order |
| ordering -o i-order |
| ordering -( i-res |
| stock -o i-res |
| ordering -( i-ship |
| ship -o i-ship |
| ordering -( i-pay |
| pay -o i-pay |
| ship ..> stock | use |
| n1 .. ordering |
