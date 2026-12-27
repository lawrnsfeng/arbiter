# What does one placed order look like as objects at run time?

An object diagram (UML 2.5.1 §9.8.4 InstanceSpecification): instance specifications named `name : Class` and underlined, an anonymous instance `: Class`, slots holding values (`attribute = value`), and links between them as instances of associations, with role names at the ends and a navigable link. Every object's class is a class from the order domain. UML Distilled ch. 6, Object Diagrams.

@classes id=snapshot title="Order 1042 on the day it was placed"
| object ada | ada : Personal |
| attr | name = "Ada Byron" |
| attr | cardToken = "tok_7731" |
| object o1042 | o1042 : Order |
| attr | number = "1042" |
| attr | placed = 2026-12-21 |
| attr | status = placed |
| object l1 | l1 : Order Line |
| attr | quantity = 2 |
| attr | amount = 39.80 EUR |
| object l2 | l2 : Order Line |
| attr | quantity = 1 |
| attr | amount = 12.00 EUR |
| object pen | pen : Product |
| attr | sku = "PEN-01" |
| object pad | : Product |
| attr | sku = "PAD-A5" |
| object pay | p77 : Card Payment |
| attr | amount = 51.80 EUR |
| ada -- o1042 | | customer | |
| o1042 -- l1 | | | lines |
| o1042 -- l2 | | | lines |
| l1 --> pen |
| l2 --> pad |
| o1042 -- pay | | | payments |
