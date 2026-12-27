# How does the order service delegate its ports to the parts inside it?

A white-box component (UML 2.5.1 §11.6.4, Distilled ch. 14): the «component» box with its icon holds three inner components. Ports on its boundary (§11.3.4) delegate through delegation connectors to the parts that do the work, the inner components are wired by an assembly connector where a socket cups a ball (§11.6.4, Figure 11.45), and the outer ports offer and need interfaces as lollipops and sockets.

@components id=order-wb title="Order service, white-box view"
| component orders | Order Service |
| port entry | entry | orders |
| port pay | payments | orders |
| component intake | Order Intake | orders |
| component pricing | Pricing | orders |
| component ledger | Payment Ledger | orders |
| interface quote | PriceQuote | orders |
| interface order-entry | OrderEntry |
| interface gateway | PaymentGateway |
| entry -o order-entry |
| pay -( gateway |
| entry --> intake | «delegate» |
| ledger --> pay | «delegate» |
| pricing -o quote |
| intake -( quote |
| intake ..> ledger | use |
