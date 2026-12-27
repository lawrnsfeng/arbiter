# Which distributor ships each line, and when is the order confirmed?

Loops and conditionals, the dispatch example situation of UML Distilled ch. 4: a loop over the line items holds an alt with three operands split by dashed separators, each with its own guard (UML 2.5.1 §17.6.3, InteractionOperatorKind alt and loop), and an opt fragment sends an asynchronous confirmation only when needed. Frames span exactly the lifelines their messages touch and nest two deep.

@sequence id=seq-dispatch title="Dispatch an order"
| actor o | :Order |
| actor l | :OrderLine |
| actor cd | careful:Distributor |
| actor ex | express:Courier |
| actor rd | regular:Distributor |
| actor m | :Messenger |
| * > o | dispatch() |
| loop | for each line item |
| o > l | getValue() |
| l > o | value | return |
| alt | value > $10,000 |
| o > cd | dispatch(line) |
| else | line.isExpress |
| o > ex | book(line) |
| else |
| o > rd | dispatch(line) |
| end |
| end |
| opt | needsConfirmation |
| o > m | confirm() | async |
| end |
