# Which parts live and die with an order, and what links three classes at once?

Composition with the filled diamond at the whole and aggregation with the hollow one (UML 2.5.1 §11.5.4, §9.5.3 AggregationKind), navigability shown with an open arrowhead and non-navigability with a cross at the other end (§11.5.4, Fig. 11.27), a bidirectional association navigable both ways, and an n-ary association drawn as a diamond joining three classes, with its name and an association class hung off the diamond (§11.5.4, Fig. 11.30). UML Distilled ch. 3 (Aggregation and Composition, Bidirectional Associations) and ch. 5 (Association Class).

@classes id=parts title="Orders, carts, shipments and the pricing triangle"
| class order | Order |
| attr | + number: String |
| class line | Order Line |
| attr | + quantity: Integer |
| class shipment | Shipment |
| attr | + trackingId: String [0..1] |
| class address | Address |
| class cart | Cart |
| class wishlist | Wish List |
| class product | Product |
| class customer | Customer |
| class season | Season |
| class price | Price |
| attr | + amount: Money |
| assoc pricing | Pricing |
| order *-- line | | 1 | lines 1..* {ordered} |
| order o-- shipment | | 1 | shipments 0..* |
| shipment x--> address | | * | deliverTo 1 |
| customer <--> cart | | owner 1 | cart 0..1 |
| wishlist o-- product | | * | * |
| line --> product | | * | 1 |
| pricing -- product | | | * |
| pricing -- customer | | | 0..* |
| pricing -- season | | | 1 |
| price .. pricing |
