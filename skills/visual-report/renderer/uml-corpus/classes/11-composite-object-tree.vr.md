# How does a recursive party hierarchy unfold into objects?

The class diagram of a reflexive composite and, beside it, an object diagram that instantiates it (UML 2.5.1 §9.8.4, §11.5.4): an abstract Party with Person and Organization under it, a reflexive parent / children association on Organization, and the instance tree it allows: underlined `name : Class` instance specifications with slots, linked by `parent` / `children` role names. UML Distilled ch. 6 (Object Diagrams, the composite of parties figure) and ch. 5 (reflexive associations).

@classes id=parties title="Parties as classes and as one company's instances"
| abstract party | Party |
| attr | + name: String |
| class person | Person |
| class org | Organization |
| person --|> party |
| org --|> party |
| party -- org | | children * | parent 0..1 |
| object acme | acme : Organization |
| attr | name = "Acme" |
| object sales | sales : Organization |
| attr | name = "Sales" |
| object ops | ops : Organization |
| attr | name = "Operations" |
| object don | don : Person |
| attr | name = "Don" |
| object tim | tim : Person |
| attr | name = "Tim" |
| acme -- sales | | parent | children |
| acme -- ops | | parent | children |
| sales -- don | | parent | children |
| ops -- tim | | parent | children |
| note n1 | The objects obey the class diagram: each child has one parent. | acme |
