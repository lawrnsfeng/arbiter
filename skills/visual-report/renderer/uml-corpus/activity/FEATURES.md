# @activity: notation coverage

Every notation element of UML 2.5.1 activity diagrams (ch. 15 Activities, ch. 16 Actions) and every situation UML
Distilled ch. 11 shows, with the corpus case that draws it. Case numbers are the file prefixes in this folder; figure
numbers are the spec's. Covered: 50. Out of scope: 10.

## Activities (ch. 15)

| Notation | UML 2.5.1 | Shown in |
|---|---|---|
| Action, rounded rectangle; long names wrap inside the box | §16.2.4, Fig. 16.7 | 01, every case |
| Control flow, open arrowhead | §15.2.4 | 01 |
| Object flow between pins and object nodes | §15.2.4, §16.2.4 | 02, 09 |
| Edge name on a flow | §15.2.4 | 02 (`posting`) |
| Edge weight `{weight=n}`, `{weight=all}` | §15.2.4, Fig. 15.21 | 02, 08 |
| Guard `[condition]` and `[else]`, on a plate beside the branch | §15.2.4, §15.3.4 | 01, 05, 06 |
| Selection and transformation behaviors on an object flow | §15.2.4, Fig. 15.16 | 02 |
| Connector: two circles with the same label are one flow | §15.2.4, Fig. 15.6, 15.19 | 08 |
| Activity frame, a rounded box named after the activity | §15.2.4, Fig. 15.22 | 07 |
| `«precondition»` / `«postcondition»` note | §15.2.4 | 07 |
| Initial node | §15.3.4 | 01 |
| Activity final node | §15.3.4, Fig. 15.28 | 01 |
| Flow final node (circle with X) | §15.3.4, Fig. 15.28, 15.45 | 01, 03, 07 |
| Decision node with guarded branches, sideways from its corners | §15.3.4, Fig. 15.33 | 01, 05, 08 |
| Decision input behavior, `«decisionInput»` note | §15.3.4, Fig. 15.41 | 08 |
| Merge node | §15.3.4 | 03, 08 |
| Combined merge and decision (one diamond, several flows in and out) | §15.3.4, Fig. 15.34 | 11 |
| Loop: a decision flowing back up into a merge's corner | §15.3.4, Fig. 15.40 | 05, 08, 10 |
| Fork node, a bar stretched over its branches | §15.3.4, Fig. 15.29 | 01, 03 |
| Join node | §15.3.4, Fig. 15.29 | 01, 03 |
| Join specification `{joinSpec = …}` | §15.3.4, Fig. 15.30 | 01, 10 |
| Combined join and fork (one bar, several flows in and out) | §15.3.4, Fig. 15.31 | 11 |
| Object node; `[state]`; `{ordering=…}` and other constraints | §15.4.4 | 02, 10 |
| Central buffer node `«centralBuffer»` | §15.4.4, Fig. 15.54 | 02 |
| Data store node `«datastore»` | §15.4.4, Fig. 15.55 | 02, 10 |
| Activity parameter nodes on the frame border (inputs on top, outputs at the bottom; left and right when flow=right) | §15.4.4, Fig. 15.56 | 07 |
| Exception handler: lightning edge to the handler body's typed input pin | §15.5.4, Fig. 15.62 | 07 |
| Swimlanes, vertical, spanning the full height | §15.6.4, Fig. 15.70 | 01, 09, 10 |
| Swimlanes, horizontal (flow=right) | §15.6.4, Fig. 15.70 | 06, 11 |
| Nested (hierarchical) partitions | §15.6.4, Fig. 15.66-15.67 | 05 |
| Multidimensional partitions (lanes × bands) | §15.6.4, Fig. 15.72 | 05, 11 |
| `«external»` partition | §15.6.4 | 01 |
| Interruptible activity region, dashed rounded box | §15.6.4, Fig. 15.68 | 03, 09 |
| Interrupting edge, zigzag where it leaves the region | §15.6.4, Fig. 15.68 | 03, 09 |
| Interruptible region inside a swimlane | §15.6.4, Fig. 15.73 | 09 |
| Note anchored to a node | §7.2.4 | 05, 07, 08 |

## Actions (ch. 16)

| Notation | UML 2.5.1 | Shown in |
|---|---|---|
| Input and output pins, small squares on the action border, with names | §16.2.4, Fig. 16.4 | 02, 07, 09 |
| Pins and the standalone object node notation side by side | §16.2.4, Fig. 16.6 | 02 |
| Value pin (an input pin holding a constant) | §16.2.4 | 07 (`currency = EUR`) |
| `«localPrecondition»` / `«localPostcondition»` notes | §16.2.4, Fig. 16.3 | 05 |
| Streaming pin `{stream}` | §16.3.4, Fig. 16.21 | 09 |
| Call behavior action, rake icon | §16.3.4, Fig. 16.15 | 04, 07 |
| Call operation action, `name (Class::operation)` | §16.3.4, Fig. 16.17 | 07 |
| Send signal action, pentagon | §16.3.4, Fig. 16.18 | 03, 06, 10 |
| Accept event action, notched rectangle; with no incoming flow it waits from the start | §16.10.4, Fig. 16.40-16.41 | 03, 09, 10 |
| Accept time event action, hourglass with its time expression | §16.10.4, Fig. 16.43 | 03, 10, 11 |
| Expansion region `«parallel»` | §16.12.4, Fig. 16.48 | 04 |
| Expansion region `«iterative»` | §16.12.4 | 09 |
| Expansion region `«stream»` | §16.12.4 | 11 |
| Expansion nodes on the region border (input and output) | §16.12.4, Fig. 16.48 | 04, 09, 11 |

## Distilled ch. 11 situations

| Situation | Shown in |
|---|---|
| Simple flow with decision, merge, fork and join | 01, 03 |
| Decomposing an action: rake, and the sub-activity as a framed activity with parameters | 07 |
| Partitions (swimlanes) | 01, 05, 06, 09, 10 |
| Signals: time signal, accept signal, send signal | 03, 06, 10 |
| Tokens and flows: object flows, edge weights | 02, 08 |
| Pins and transformations | 02 |
| Expansion regions | 04, 09, 11 |
| Flow final | 01, 03 |
| Join specifications | 01, 10 |
| A whole order-to-cash flow near the node and flow budgets | 10 |

## Out of scope

| Notation | Why |
|---|---|
| Structured activity, conditional, loop and sequence nodes (§16.11) | Not in Distilled ch. 11; draw a loop with a decision and a merge, or a call behavior action to a sub-activity. |
| Exception pin marker, the small triangle (§16.3.4, Fig. 16.19) | The exception type shows on the handler's input pin and its lightning edge, as Distilled draws it. |
| Parameter sets (§16.3.4, Fig. 16.23) | Rare; draw one activity per parameter set. |
| Partition named inside the action, `(Partition) Action` (Fig. 15.71) | Swimlanes say the same; a node sits in one lane and one band. |
| Note anchored to a flow | Notes anchor to nodes, regions and lanes; selection and transformation behaviors sit on a plate beside their flow instead. |
| Pins drawn with arrows inside (Fig. 16.5) and effect annotations (Fig. 16.20) | Direction is clear from the side the pin sits on; effects are rare. |
| Multicast and multireceive on an edge (Fig. 15.18) | Not in Distilled; write `{multicast}` as the flow label if needed. |
| Object, link, structural feature and variable actions (§16.4-16.9) | Not in Distilled; write them as actions with a plain label. |
| Expansion region shorthand for a single node (Fig. 16.49) | The full region says the same with one node inside it. |
| A node in two partitions of one dimension | UML allows it only with the in-node notation; lanes here form a strict grid. |
