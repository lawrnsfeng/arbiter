# How do payment methods sit behind an abstract class and an interface?

An interface as a box with the «interface» keyword and its operations, realized by a class (dashed line, hollow triangle; UML 2.5.1 §10.4.4). An abstract class with an abstract operation in italic (§9.2.3), generalization under it, and «use» and «create» dependencies (§7.7.4). Payment Method carries Fowler's responsibilities compartment, an extra named compartment UML 2.5.1 §9.2.4 allows. UML Distilled ch. 5, Responsibilities, Interfaces and Abstract Classes.

@classes id=payments title="Payment methods behind interfaces"
| interface gateway | Payment Gateway |
| op | + authorize(in amount: Money): Authorization |
| op | + capture(in auth: Authorization) |
| abstract method | Payment Method |
| attr | # holder: String |
| op | + {abstract} charge(in amount: Money): Receipt |
| op | + describe(): String |
| resp | Charges the holder and returns a receipt |
| resp | Never stores card numbers |
| class card | Card Payment |
| attr | - maskedNumber: String |
| op | + charge(in amount: Money): Receipt |
| class transfer | Bank Transfer |
| attr | - iban: Iban |
| op | + charge(in amount: Money): Receipt |
| class stripe | Stripe Gateway |
| class receipt | Receipt |
| card --|> method |
| transfer --|> method |
| stripe ..|> gateway |
| method ..> gateway | «use» |
| method ..> receipt | «create» |
