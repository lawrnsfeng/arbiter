# What is a checkout made of, and how are its parts wired?

A composite structure (UML 2.5.1 §11.2–11.3, Figures 11.4 and 11.9; Distilled ch. 13): the structured class Checkout shows its parts as `name : Type [multiplicity]`, a reference part it does not own as a dashed box, connectors between parts with the multiplicity at each end and a connector name, ports on its boundary with a provided and a required interface, a port on an inner part, and delegation connectors from the outer ports to the parts that serve them.

@components id=checkout-cs title="Checkout, internal structure"
| class checkout | Checkout |
| port web | web : ShopPort | checkout |
| port psp | psp | checkout |
| part cart | cart : Cart | checkout | 1 |
| part lines | lines : OrderLine | checkout | 1..* |
| part pricer | pricer : PriceEngine | checkout | 1 |
| part payer | payer : PaymentClient | checkout | 1 |
| port out | out | payer |
| ref buyer | buyer : Customer | checkout | 1 |
| interface shopping | Shopping |
| interface acquirer | Acquirer |
| note n1 | The customer is referenced, not owned: it outlives the checkout. | checkout |
| web -o shopping |
| psp -( acquirer |
| web --> cart | «delegate» |
| cart -- lines | holds | 1 | 1..* |
| lines -- pricer | prices | * | 1 |
| cart -- buyer | owner | * | 1 |
| pricer -- payer | total | 1 | 1 |
| out --> psp | «delegate» |
| n1 .. buyer |
