# @components: notation coverage

Every notation element of UML 2.5.1 ch. 11 (structured classifiers, encapsulated classifiers, classes, collaborations,
components) and every situation of *UML Distilled* ch. 13 (composite structures), 14 (component diagrams) and 15
(collaborations), with the case that shows it. Covered: 41. Out of scope: 6.

| Notation (UML 2.5.1 section) | Row syntax | Case |
|---|---|---|
| Component box with «component» keyword (§11.6.4) | `component <id>` | 01, 02, 03, 06, 07 |
| Component icon in the top-right corner (§11.6.4) | automatic | 01, 02, 03, 06, 07 |
| Stereotype replacing the default keyword (`«service»`) | label `«service» Payments` | 03, 07 |
| «subsystem» (Annex C standard stereotype; Distilled ch. 14) | `subsystem <id>` | 03, 07 |
| Instance-level component `: Type`, underlined (§11.6.4) | label `: ShopBackend` | 06 |
| Black-box view: «provided interfaces» compartment (§11.6.4, Fig. 11.39) | compartments `«provided interfaces» A; B` | 02 |
| Black-box view: «required interfaces» compartment | compartments | 02 |
| Black-box view: «realizations» compartment | compartments | 02 |
| Black-box view: «artifacts» compartment | compartments | 02 |
| White-box view: components nested inside a component (§11.6.4, Fig. 11.43) | `in` cell | 01, 03, 07 |
| Provided interface as a ball / lollipop (§10.4.4, §11.6.4) | `a -o i` | 01, 03, 06, 07 |
| Required interface as a socket (§10.4.4) | `a -( i` | 01, 04, 06, 07 |
| Assembly connector: socket cupping the ball (§11.6.4, Fig. 11.45) | one `-o` and one `-(` on the same interface | 01, 03, 06, 07 |
| Assembly between two ports | `-o` / `-(` from ports | 06 |
| Interface in box form with «interface» and operations (§10.4.4) | `interface <id> \| Name \| \| op(); op()` | 02, 07 |
| Interface realization to a box-form interface (dashed, hollow triangle) | `a -o i` when `i` is a box | 02, 07 |
| Usage dependency «use» on a required box-form interface | `a -( i` when `i` is a box | 02 |
| Component realization by classifiers (§11.6.3, Fig. 11.42) | `class ..\|> component` | 02 |
| Component dependency (§7.7.4) | `a ..> b \| use` | 02, 03, 07 |
| Component generalization (§9.9.7) | `a --\|> b` | 06 |
| Port: small square on the boundary (§11.3.4) | `port <id> \| name \| owner \| side` | 01, 04, 06, 07 |
| Typed port `name : Type` | port label | 04, 06 |
| Port with both a provided and a required interface (Fig. 11.15) | `-o` and `-(` from one port | 06 |
| Several interfaces on one port | two `-o` from one port | 06 |
| Port on a part (§11.3.4) | `port <id> \| \| <part>` | 04 |
| Port side chosen by the author (N, E, S, W) or by the flow | `side` cell | 06 (default in 01, 04, 07) |
| Delegation connector from an outer port to an inner part (§11.2.4, Fig. 11.45) | `port --> part \| «delegate»` | 01, 04, 07 |
| Delegation connector from an inner part to an outer port | `part --> port` | 01, 04, 07 |
| Structured classifier with its internal structure compartment (§11.2.4, Fig. 11.4) | `class <id>` holding parts | 04, 05 |
| Part `name : Type` (§11.2.4) | `part <id> \| name : Type \| owner` | 04, 05 |
| Part multiplicity `[1..*]` | `multiplicity` cell | 04, 05 |
| Reference (non-composite) part as a dashed box (§11.2.4) | `ref <id>` | 04 |
| Connector between parts (§11.2.4) | `a -- b` | 04 |
| Connector name | relation label | 04 |
| Connector end multiplicities / end role names | `tail` / `head` cells | 04, 05 |
| Collaboration as a dashed ellipse with a name compartment (§11.7.4, Fig. 11.44) | `collaboration <id>` | 05 |
| Collaboration roles `name : Type`, with multiplicity (§11.7.4) | `role <id>` | 05 |
| Connectors between roles | `a -- b` | 05 |
| Collaboration use `name : Collaboration` as a dashed ellipse (§11.7.4, Fig. 11.47; Distilled ch. 15 pattern occurrence) | `use <id>` | 05 |
| Role binding: dashed line labelled with the role name | `use .. part \| role` | 05 |
| Notes attached to elements (§7.2.4) | `note <id>` + `n .. x` | 02, 03, 04, 05, 07 |
| Classifier box with attributes and operations compartments | `class <id> \| … \| \| a; op()` | 02 |

## Out of scope

| Notation | Reason |
|---|---|
| «represents» dependency from a collaboration use to its owning classifier (§11.7.4) | the use sits inside its owner, so the arrow would point outward at the box around it; say it in a note. A `..>` with label `represents` still draws for a free-standing use. |
| N-ary assembly (one ball cupped by several sockets) | one socket per ball keeps every assembly readable; give each client its own interface row with the same name (case 07 does this for Login). |
| Part showing its own internal parts (nested white-box) | one level of internal structure per diagram, as Distilled advises; draw the part's type in its own diagram. |
| Behavior port (port wired to a small state symbol, §11.3.4) | rare in practice and not in Distilled; name the port `behavior` instead. |
| Port multiplicity drawn as stacked squares | write the multiplicity in the port label, `p : T [2]`. |
| Component icon used alone, without the box (iconic notation) | Distilled and the spec's main figures use the box; the box carries the name and compartments. |
