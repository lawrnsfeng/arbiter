# How do customers, orders and products relate in the order domain?

Class boxes with attribute and operation compartments (UML 2.5.1 §9.2.4, §11.4.4), binary associations with names, reading triangle, role names, multiplicities and navigability (§11.5.4), composition (§11.5.4), generalization with a shared arrowhead and an abstract general class in italic (§9.9.7), a derived association end `/bought` (§9.5.4), a dependency (§7.7.4) and a note anchored to a class (§7.2.4). The core class diagram of UML Distilled ch. 3.

@classes id=order-domain title="Orders, their lines and their customers"
| abstract customer | Customer |
| attr | + name: String |
| attr | + address: Address [0..1] |
| op | + {abstract} creditRating(): Rating |
| class corporate | Corporate Customer |
| attr | + contactName: String |
| attr | + creditLimit: Money |
| op | + billForMonth(month: Integer) |
| op | + remind() |
| class personal | Personal Customer |
| attr | + creditCardNumber: String {readOnly} |
| class order | Order |
| attr | + dateReceived: Date [0..1] |
| attr | + isPrepaid: Boolean = false |
| attr | + number: String {readOnly} |
| attr | + / total: Money |
| op | + dispatch() |
| op | + close() |
| class line | Order Line |
| attr | + quantity: Integer |
| attr | + price: Money |
| class product | Product |
| class employee | Employee |
| class mailer | Mailer |
| corporate --|> customer |
| personal --|> customer |
| customer -- order | places > | 1 | * |
| order *-- line | | 1 | lineItems * {ordered} |
| line --> product | | * | 1 |
| corporate --> employee | | * | salesRep 0..1 |
| order ..> mailer | «use» |
| customer --> product | | * | /bought * |
| note n1 | Credit rating is set by the finance team, never by sales. | customer |
