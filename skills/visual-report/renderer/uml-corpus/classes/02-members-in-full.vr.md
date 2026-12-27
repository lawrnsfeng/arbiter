# What can one attribute or operation line say about an order?

Full property and operation syntax (UML 2.5.1 §9.5.4 and §9.6.4): all four visibilities (+ public, - private, # protected, ~ package), derived `/` attributes, types, multiplicities, default values, the property strings {readOnly}, {ordered}, {unique}, {id} and {query}, static members underlined (§9.4.3), an abstract operation in italic, parameters with in, out and inout directions and return types. Compartments are suppressed where a class shows none (§9.2.4): Money keeps only its name, Ledger shows an empty attribute compartment above its operations. A «signal» classifier sent with «send» (§10.3.4), a constraint in braces in a note anchored to the class (§7.6.4), and a free-standing comment (§7.2.4). UML Distilled ch. 3 (Properties, Operations) and ch. 5 (Static Operations and Attributes, Derived Properties).

@classes id=members title="An order, written out member by member"
| abstract order | Order | {persistent} |
| attr | + number: OrderNumber {readOnly, id} |
| attr | - dateReceived: Date [0..1] |
| attr | # status: OrderStatus = draft |
| attr | ~ auditTrail: String [*] {ordered, unique} |
| attr | + / total: Money |
| attr | + / lineCount: Integer = lines->size() |
| attr | + {static} nextNumber: Integer = 1 |
| op | + {static} create(in customer: Customer): Order |
| op | + addLine(in product: Product, in quantity: Integer = 1) |
| op | + price(out tax: Money, inout discount: Money): Money {query} |
| op | # {abstract} validate(): Boolean |
| op | - recalculate() |
| datatype money | Money |
| class ledger | Ledger |
| op | + post(in order: Order) |
| op | + balance(): Money {query} |
| signal captured | OrderCaptured |
| attr | + at: Instant |
| order ..> money | «use» |
| order ..> captured | «send» |
| note rule | {total = sum of line amounts} | order |
| note legend | Member lines follow UML 2.5.1 §9.5.4 and §9.6.4. |
| ledger ..> order | «call» |
