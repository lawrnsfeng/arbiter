# How is the payments package owned, shown without drawing one inside the other?

Package nesting by the containment line with the circle-plus at the owner (UML 2.5.1 §12.2.4 and Fig. 12.4, the alternative to drawing members inside), name-only packages under a «model» stereotype, classifiers owned by a package through the same circle-plus, visibility marks on the owned elements, and a «use» dependency between owned packages. UML Distilled ch. 7, Packages (nested packages and fully qualified names: Common::Money names a class of a package not drawn here, §7.4.4 NamedElement qualified name).

@packages id=owned title="Payments and what it owns"
| package payments | Payments | | model |
| package gateways | Gateways |
| package ledger | Ledger |
| package refunds | Refunds |
| class pay | + PaymentService |
| class fx | - CurrencyConverter |
| interface port | + GatewayPort |
| class money | Common::Money |
| payments +-- gateways |
| payments +-- ledger |
| payments +-- refunds |
| payments +-- pay |
| payments +-- fx |
| gateways +-- port |
| refunds ..> ledger | «use» |
| pay ..> gateways | «use» |
| fx ..> money | «use» |
