# @classes: notation coverage

Every notation element of UML 2.5.1 class and object diagrams (ch. 7 Common Structure as used on class diagrams,
ch. 9 Classification, ch. 10 Simple Classifiers, ch. 11 Structured Classifiers basics; Annex B), and every situation
UML Distilled (3rd ed.) ch. 3, 5 and 6 shows, with the case that shows it. Case files are in this folder.

## Classifiers

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Class box: name, attribute and operation compartments | §9.2.4, §11.4.4 | ch. 3 | 01, 02, 09 |
| Suppressed compartments (name only) | §9.2.4 | ch. 3 | 01 (Product, Mailer), 02 (Money) |
| Empty attribute compartment above operations | §9.2.4 | ch. 3 | 02 (Ledger) |
| Ellipsis `…` for members left out | §9.2.4 | ch. 3 | 09 (Product) |
| Extra named compartment (responsibilities) | §9.2.4 | ch. 5 Responsibilities | 03 (Payment Method) |
| Abstract class, name in italic | §9.2.3 | ch. 5 | 01, 03, 05, 09, 11 |
| Keyword / stereotype «…» above the name | §7.8.4, §22 | ch. 3 Keywords | 03, 08 («entity») |
| Property string on a class `{leaf}`, `{persistent}` | §9.2.4 | ch. 3 | 02, 08 |
| Interface as a box «interface» | §10.4.4 | ch. 5 | 03, 04 |
| Provided interface (ball, lollipop) | §10.4.4 | ch. 5 Fig. 5.6 | 04 |
| Required interface (socket) | §10.4.4 | ch. 5 Fig. 5.6 | 04 |
| Assembly: socket around a ball | §10.4.4, §11.2.4 | ch. 5 | 04 |
| Enumeration with literals | §10.5.4 | ch. 5 Enumerations | 05, 08, 09 |
| Data type «dataType» | §10.2.4 | ch. 5 Reference and Value Objects | 02, 08 |
| Primitive type «primitive» | §10.2.4 | ch. 5 | 08 |
| Signal «signal» | §10.3.4 | ch. 5 | 02 |
| Active class (double side bars) | §11.4.4 | ch. 5 Active Class | 08 |
| Template class with the dashed parameter box | §7.3.4, §9.3.4 | ch. 5 Parameterized Class | 08 (List) |
| Bound class via «bind» with substitution | §7.3.4 | ch. 5 | 08 (OrderLineList) |
| Anonymous bound class `List<T -> X>` | §7.3.4 | ch. 5 | 08 |
| Nested (inner) class with circle-plus | §9.2.4 nestedClassifier | ch. 5 | 08 (Job in Dispatch Scheduler) |

## Members

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Visibility + - # ~ | §7.4.4 | ch. 5 Visibility | 02 |
| Attribute type, multiplicity, default value | §9.5.4 | ch. 3 Properties | 02 |
| Property strings {readOnly} {ordered} {unique} {id} | §9.5.4 | ch. 3, ch. 5 Read-Only and Frozen | 02 |
| Derived attribute `/name` | §9.5.4 | ch. 5 Derived Properties | 01, 02, 09 |
| Static attribute and operation, underlined | §9.4.3 | ch. 5 Static Operations | 02 |
| Operation parameters with in / out / inout, defaults, return type | §9.6.4 | ch. 3 Operations | 02 |
| Query operation {query} | §9.6.4 | ch. 3 | 02, 09 |
| Abstract operation in italic | §9.6.4 | ch. 5 | 02, 03, 05 |
| Enumeration literals | §10.5.4 | ch. 5 | 05, 08 |

## Relationships

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Binary association | §11.5.4 | ch. 3 | 01, 06, 09 |
| Association name with reading-direction triangle | §11.5.4 | ch. 3 | 01, 09, 12 |
| Role names at each end | §11.5.4 | ch. 3 | 01, 06, 07, 09 |
| Multiplicities at each end | §7.5.4 | ch. 3 Multiplicity | 01, 06, 07, 09 |
| Navigable end (open arrowhead) | §11.5.4 | ch. 3 | 01, 07, 09 |
| Non-navigable end (cross) | §11.5.4 | ch. 3 | 07 (Shipment end) |
| Bidirectional association, navigable both ways | §11.5.4 | ch. 3 Bidirectional Associations | 07 (Customer–Cart) |
| Derived association end `/role` | §11.5.4 | ch. 5 Derived Properties | 01 (`/bought`) |
| Property strings on ends `{ordered}` | §11.5.4 | ch. 3 | 01, 07, 09 |
| Aggregation (hollow diamond) | §9.5.3, §11.5.4 | ch. 5 Aggregation and Composition | 07 |
| Composition (filled diamond) | §9.5.3, §11.5.4 | ch. 5 | 01, 07, 09 |
| Generalization (hollow triangle), general above specific | §9.9.7 | ch. 3 Generalization | 01, 03, 05, 09 |
| Shared-target style (one arrowhead per general class) | §9.9.7 | ch. 3 | 01, 05, 09 |
| Generalization sets {complete, disjoint}, {overlapping} | §9.7.4 | ch. 5 Multiple and Dynamic Classification | 05 |
| Generalization set discriminator name, «dynamic» set | §9.7.4 | ch. 5 | 05 |
| Powertype on a generalization set `kind : DoctorKind` | §9.7.4 | ch. 5 | 05 |
| Realization (dashed line, hollow triangle) | §10.4.4 | ch. 5 | 03, 04 |
| Dependency (dashed line, open arrowhead) | §7.7.4 | ch. 3 Dependencies | 01, 02, 03, 08 |
| Dependency keywords «use» «create» «call» «instantiate» «send» «bind» | §7.7.4, Annex C | ch. 3 | 01, 02, 03, 08 |
| Association class (dashed line to the association) | §11.5.4 | ch. 5 Association Class | 06 (Membership) |
| Association class on an n-ary association | §11.5.4 | ch. 5 | 07 (Price) |
| Qualified association (qualifier box on the class) | §11.5.4 | ch. 5 Qualified Associations | 06, 09 |
| N-ary association (diamond) with its name | §11.5.4 | ch. 5 | 07 (Pricing) |
| Reflexive association | §11.5.4 | ch. 3 | 06 (manager / reports), 11 |
| {xor} constraint between associations | §7.6.4 | ch. 3 Constraint Rules | 06 |
| Nesting (circle-plus at the owner) | §9.2.4 | ch. 5 | 08 |

## Comments and constraints

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Note anchored to an element | §7.2.4 | ch. 3 Notes and Comments | 01, 02, 05, 09, 11, 12 |
| Free-standing comment | §7.2.4 | ch. 3 | 02 (legend) |
| Constraint in braces in a note | §7.6.4 | ch. 3 Constraint Rules | 02 (`{total = sum of line amounts}`) |

## Object diagrams

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Instance specification `name : Class`, underlined | §9.8.4 | ch. 6 | 10, 11, 12 |
| Anonymous instance `: Class` | §9.8.4 | ch. 6 | 10, 12 |
| Slots `attribute = value` | §9.8.4 | ch. 6 | 10, 11, 12 |
| Links with role names | §9.8.4 | ch. 6 | 10, 11, 12 |
| Link with the association name and reading triangle | §9.8.4 | ch. 6 | 12 |
| Navigable link | §9.8.4 | ch. 6 | 10, 12 |
| Several instances of one class | §9.8.4 | ch. 6 | 10, 11, 12 |
| Objects beside the class diagram they instantiate | §9.8.4 | ch. 6 (party composite) | 11 |
| Note on an object | §7.2.4 | ch. 6 | 11, 12 |

## Size

| Situation | Case |
| --- | --- |
| A fifteen-class domain model at the soft budget | 09 |

## Out of scope

| Notation | Why |
| --- | --- |
| Association-end ownership dot (§11.5.4) | Optional in UML 2.5.1, never used in UML Distilled; ownership reads from navigability. |
| Generalization set as a dashed line across the generalization lines (§9.7.4 alternative) | UML allows either form; the label beside the arrowhead is the form Distilled uses. |
| Stereotype icons and images (§22.3.4) | A graphical profile icon needs a profile; keywords in guillemets cover every Distilled figure. |
| Named attribute / operation compartment headers | Optional; Distilled never shows them (the responsibilities compartment is named, case 03). |
| Receptions compartment for signals (§10.3.4) | Rare; a reception is written as an operation with «signal» in its line. |
| Ports, parts and connectors (§11.3) | Composite structure diagrams have their own UML directive. |
| Instance of an association class, link qualifier values, value specifications beyond literals | Not shown in UML Distilled; slots hold any value text. |
