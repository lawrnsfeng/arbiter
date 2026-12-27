# How does a membership carry its own data, and how is an order line looked up?

An association class joined to its association by a dashed line (UML 2.5.1 §11.5.4, Fig. 11.26), a qualified association with the qualifier box on the class edge and the multiplicity it narrows to (§11.5.4, Fig. 11.37), a reflexive association with role names at both ends (manager / reports), and an {xor} constraint as a dashed line between two associations that share an end (§7.6.4). UML Distilled ch. 5, Association Class, Qualified Association, and ch. 3 Constraints.

@classes id=membership title="Memberships, accounts and the order-line index"
| class person | Person |
| attr | + name: String |
| class club | Club |
| attr | + name: String |
| class membership | Membership |
| attr | + joined: Date |
| attr | + tier: Tier = standard |
| class account | Account |
| attr | + balance: Money |
| class company | Company |
| class order | Order |
| class line | Order Line |
| attr | + quantity: Integer |
| class product | Product |
| person -- club | | members * | clubs * | membership |
| person -- person | | manager 0..1 | reports * |
| account -- person | | * | owner 0..1 |
| account -- company | | * | owner 0..1 |
| constraint account | {xor} | person, company |
| order --> line | | [product] | 0..1 |
| line --> product | | * | 1 |
