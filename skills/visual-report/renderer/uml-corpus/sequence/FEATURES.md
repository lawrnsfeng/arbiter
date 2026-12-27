# @sequence: UML 2.5.1 notation coverage

Every notation element of sequence diagrams in UML 2.5.1 (ch. 17 Interactions, Annex B), and every situation UML Distilled
(3rd ed.) ch. 4 shows, with the corpus case that shows it. Covered: 56. Out of scope: 10.

| Element (UML 2.5.1 section) | Draft syntax | Case |
|---|---|---|
| Interaction frame `sd Name` around the diagram (§17.2.4) | `title=` | every case |
| Lifeline `name:Type` (§17.3.4) | `\| actor o \| order:Order \|` | 01, 03, 04 |
| Anonymous lifeline `:Type` (§17.3.4) | `\| actor p \| :Product \|` | 01, 02 |
| Lifeline with a selector `name[i]:Type` (§17.3.4) | `\| actor l \| line[i]:OrderLine \|` | 01 |
| Actor as a lifeline, stick figure (§18.1.4) | `\| actor c \| Customer \| actor \|` | 05, 07, 09, 10 |
| Synchronous call, solid line, filled head (§17.4.4) | `\| a > b \| op() \|` | 01, 02, 06 |
| Asynchronous message, open head (§17.4.4) | style `async` | 03, 05, 07, 09 |
| Reply, dashed line, open head, with return value (§17.4.4) | style `return`, label `x = op(): v` | 01, 02, 06 |
| Create message to a lifeline that starts mid-diagram (§17.4.3 createMessage) | style `create` | 03, 10 |
| Delete message ending in a destruction X (§17.4.3 deleteMessage, §17.2.3) | style `delete` | 03, 10 |
| Destruction occurrence on its own (§17.2.3) | `\| destroy s \|` | 03 |
| Found message from a dot (§17.4.3 MessageKind found) | `\| * > b \| … \|` | 01, 02, 03, 04 |
| Lost message to a dot (§17.4.3 MessageKind lost) | `\| a > * \| … \|` | 05 |
| Gate on the diagram frame, message entering (§17.8) | `\| [ > a \| … \|` | 08 |
| Gate on the diagram frame, message leaving (§17.8) | `\| a > ] \| … \|` | 08 |
| Execution specification, activation bar (§17.2.4.4) | derived from calls and replies | every case |
| Self call with a nested execution specification (§17.2.4.4) | `\| a > a \| op() \|` | 01, 06, 10 |
| Self reply leaving the nested bar | `\| a > a \| v \| return \|` | 01, 02 |
| Recursion, bars stacking one step per level | nested self calls | 02 |
| Callback into an active lifeline | call into a lifeline already active | 02 |
| alt with several operands, each with a guard (§17.6.3) | `\| alt \| g \|` … `\| else \| g \|` … `\| end \|` | 04, 08, 10 |
| Guardless last alt operand reads `[else]` | `\| else \|` | 04, 08 |
| opt (§17.6.3) | `\| opt \| g \|` | 04, registry example |
| loop with a guard (§17.6.3) | `\| loop \| g \|` | 01, 04, 10 |
| loop with bounds `loop(1,3)` (§17.6.3) | `\| loop(1,3) \| g? \|` | 06 |
| par, operands split by dashed lines (§17.6.3) | `\| par \|` … `\| else \|` | 05 |
| break (§17.6.3) | `\| break \| g \|` | 06 |
| critical (§17.6.3) | `\| critical \|` | 05 |
| neg (§17.6.3) | `\| neg \|` | 06 |
| assert (§17.6.3) | `\| assert \|` | 06 |
| strict (§17.6.3) | `\| strict \|` … `\| else \|` | 07 |
| seq, weak sequencing (§17.6.3) | `\| seq \|` … `\| else \|` | 07 |
| ignore with its message list (§17.6.3) | `\| ignore \| heartbeat, ping \|` | 07 |
| consider with its message list (§17.6.3) | `\| consider \| alert \|` | 07 |
| Nested combined fragments, frames inside frames | rows nest up to `seq-fragment-depth` | 04, 07, 10 |
| Guard `[g]` under the operator pentagon | guard cell | 01, 04, 06, 10 |
| Frames span exactly the lifelines their rows touch | derived | every fragment case |
| Interaction use `ref` over some lifelines (§17.7) | `\| ref co inv \| Reserve stock \|` | 08 |
| Interaction use over every lifeline (§17.7) | `\| ref \| Log checkout \|` | 08 |
| Interaction use inside a combined fragment | ref row inside alt | 08 |
| State invariant as a state symbol (§17.2.4 StateInvariant) | `\| state atm \| Idle \|` | 09 |
| State invariant as a constraint in braces (§17.2.4) | `\| state atm \| {pinTries <= 3} \|` | 09 |
| Time observation `t=now` (§8.4.4) | `\| time \| t=now \|` | 09 |
| Time constraint `{t..t+3}` on a receive (§8.4.4) | `\| time \| {t..t+3} \| receive \|` | 09 |
| Duration observation `d=duration` (§8.4.4) | `\| time \| d=duration \|` | 06 |
| Duration constraint between two messages (§8.4.4) | `\| duration m1 m2 \| {0..2 s} \|` | 09, registry example |
| General ordering, dotted with a mid arrow (§17.5 GeneralOrdering) | `\| order m1 m2 \|` | 09 |
| Note on a lifeline (§7.4 Comment) | `\| note db \| text \|` | 03, 09 |
| Note on a message (§7.4 Comment) | `\| note \| text \|` under the message | 03, 09, 10 |
| Phase band (house addition, not UML) | `\| phase \| label \|` | 03 |
| Distilled ch. 4: centralized control | | 01 |
| Distilled ch. 4: distributed control | | 02 |
| Distilled ch. 4: creating and deleting participants | | 03 |
| Distilled ch. 4: loops, conditionals and the like | | 04 |
| Distilled ch. 4: synchronous and asynchronous calls | | 05 |
| Stress near the budgets (6 lifelines, 15 rows, nesting 2) | | 10 |

## Out of scope

| Element | Reason |
|---|---|
| Lifeline decomposition (`ref` inside a lifeline head, §17.3.4) | Needs a second diagram to point at; an interaction use (`ref` row) shows the same reuse. |
| Formal and actual gates on combined fragments and interaction uses (§17.8) | Drawn messages end on the covered lifelines instead; only diagram-frame gates are drawn. |
| Coregion (§17.6.4) | Shorthand for a par on one lifeline; write a `par` fragment. |
| Continuation (§17.6.3, Continuation) | Rare, and Distilled does not use it; split the diagram and use `ref`. |
| Slanted messages (send and receive at different heights, §17.4.4) | Every message is one row; a duration constraint expresses the delay. |
| Execution specification drawn as an action box (§17.2.4.4 alternative notation) | The activation bar is the notation Distilled and readers expect. |
| UML 1 iteration markers and message guards (`*[for each]`) | Not UML 2.5.1; Distilled ch. 4 replaces them with loop and alt frames. |
| Sequence numbers on messages | Communication-diagram notation (@communication). |
| Interaction overview diagrams (§17.10) | A different diagram type. |
| Timing diagrams (§17.11) | A different diagram type. |
