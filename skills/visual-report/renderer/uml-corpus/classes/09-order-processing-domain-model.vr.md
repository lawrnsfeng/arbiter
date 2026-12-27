# What does the whole order-processing domain model look like on one page?

A fifteen-class domain model at the soft budget (UML 2.5.1 ch. 9-11 together): abstract classes in italic with two inheritance trees, composition, navigable and plain associations with role names and multiplicities on every end, a qualified association, an enumeration, a «use» dependency, a note, and an ellipsis `…` marking members left out of a compartment (§9.2.4). The conceptual-perspective class diagram UML Distilled ch. 3 builds up, at the size a real model reaches.

@classes id=domain title="Order processing: the domain model"
| abstract customer | Customer |
| attr | + name: String |
| attr | + / creditLimit: Money |
| class corporate | Corporate |
| attr | + creditRating: Rating |
| class personal | Personal |
| attr | + cardToken: String [0..1] |
| class employee | Employee |
| class order | Order |
| attr | + number: String {id} |
| attr | + placed: Date |
| attr | + status: OrderStatus |
| op | + total(): Money {query} |
| enum status | OrderStatus |
| attr | draft |
| attr | placed |
| attr | shipped |
| class line | Order Line |
| attr | + quantity: Integer |
| attr | + / amount: Money |
| class product | Product |
| attr | + sku: String {id} |
| attr | … |
| abstract payment | Payment |
| attr | + amount: Money |
| class card | Card Payment |
| class transfer | Bank Transfer |
| class invoice | Invoice |
| attr | + due: Date |
| class shipment | Shipment |
| class address | Address |
| class warehouse | Warehouse |
| corporate --|> customer |
| personal --|> customer |
| corporate --> employee | | * | salesRep 0..1 |
| customer -- order | places > | 1 | * |
| customer *-- address | | 1 | addresses 1..* |
| order *-- line | | 1 | lines 1..* {ordered} |
| line --> product | | * | 1 |
| order -- payment | | 1 | payments 0..* |
| card --|> payment |
| transfer --|> payment |
| order -- invoice | | 1 | 0..1 |
| order -- shipment | | 1 | 0..* |
| shipment --> address | | * | deliverTo 1 |
| warehouse --> product | | [sku] | 0..1 |
| warehouse -- shipment | ships > | 1 | * |
| order ..> status | «use» |
| note n1 | Credit limit is derived from the rating and payment history. | customer |
