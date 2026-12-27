# Which classes play the roles of a sale?

A collaboration and a collaboration use (UML 2.5.1 §11.7, Figures 11.44–11.47; Distilled ch. 15): the collaboration Sale is a dashed ellipse whose roles (`name : Type`, one with a multiplicity) are linked by connectors. Inside the structured class Storefront a collaboration use `checkout : Sale`, again a dashed ellipse, binds each role to the part that plays it with a dashed line named by the role.

@components id=sale-collab title="The Sale collaboration and where it is used"
| collaboration sale | Sale |
| role buyer | buyer : Customer | sale |
| role seller | seller : Merchant | sale |
| role item | item : Product | sale | 1..* |
| buyer -- seller | negotiates |
| buyer -- item | buys | 1 | 1..* |
| class store | Storefront |
| use checkout | checkout : Sale | store |
| part shopper | shopper : Account | store |
| part shop | shop : WebStore | store |
| part goods | goods : CatalogItem | store | 1..* |
| checkout .. shopper | buyer |
| checkout .. shop | seller |
| checkout .. goods | item |
| note n1 | Each role is bound to the part that plays it. | store |
| n1 .. checkout |
