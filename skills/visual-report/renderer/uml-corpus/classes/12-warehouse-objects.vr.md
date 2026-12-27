# Which shipments did one warehouse send, and how do the objects reach them?

An object diagram mixing named and anonymous instance specifications with slots (UML 2.5.1 §9.8.4), links that keep their association's name and reading triangle, role names on link ends, a link to an object whose slot holds a value of an enumeration, and a note on an object. UML Distilled ch. 6, Object Diagrams (instances of the same class shown more than once).

@classes id=shipments title="Warehouse W2 and the shipments it sent"
| object w2 | w2 : Warehouse |
| attr | code = "W2" |
| attr | city = "Rotterdam" |
| object s1 | s1 : Shipment |
| attr | status = delivered |
| attr | trackingId = "NL-88123" |
| object s2 | s2 : Shipment |
| attr | status = in transit |
| attr | trackingId = "NL-88207" |
| object s3 | : Shipment |
| attr | status = packed |
| object home | : Address |
| attr | street = "Keizersgracht 1" |
| object office | : Address |
| attr | street = "Wilhelminakade 9" |
| w2 -- s1 | ships > |
| w2 -- s2 | ships > |
| w2 -- s3 | ships > |
| s1 --> home | | | deliverTo |
| s2 --> office | | | deliverTo |
| s3 --> office | | | deliverTo |
| note n1 | s3 has no tracking id yet: the slot is left out, not empty. | s3 |
