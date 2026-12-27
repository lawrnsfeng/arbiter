# How do templates, enumerations, data types and active classes look side by side?

A template class with its parameter in the dashed box at the top right corner, a class bound to it through a «bind» dependency with the substitution, and an anonymous bound class named by its binding `List<T -> Product>` (UML 2.5.1 §7.3.4, Fig. 7.16), an enumeration with its literals (§10.5.4), a data type and a primitive type (§10.2.4), an active class with doubled side bars (§11.4.4), a class nested in another and joined by the circle-plus (§9.2.4 nesting), a user stereotype «entity» with a property string {leaf}, and dependencies with the keywords «instantiate», «create» and «call» (§7.7.4). UML Distilled ch. 5 (Parameterized Class, Enumerations, Active Class, Keywords) and ch. 6.

@classes id=kinds title="Templates, value types and an active scheduler"
| class list | List | | T |
| op | + add(in item: T) |
| op | + get(in index: Integer): T {query} |
| class lines | OrderLineList |
| class order | Order | entity, {leaf} |
| attr | + status: OrderStatus = draft |
| attr | + total: Money |
| enum status | OrderStatus |
| attr | draft |
| attr | placed |
| attr | shipped |
| attr | cancelled |
| datatype money | Money |
| attr | + amount: Decimal |
| attr | + currency: CurrencyCode |
| primitive code | CurrencyCode |
| active scheduler | Dispatch Scheduler |
| op | + tick() |
| class job | Job |
| attr | + dueAt: Instant |
| class factory | Order Factory |
| class picks | List<T -> Product> |
| lines ..> list | «bind» <T -> Order Line> |
| order --> lines | | | lines 1 |
| scheduler +-- job |
| scheduler ..> order | «call» |
| factory ..> order | «instantiate» |
| scheduler ..> job | «create» |
| job --> picks | | | items 1 |
