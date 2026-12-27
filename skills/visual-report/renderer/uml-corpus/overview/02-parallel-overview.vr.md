# Which interactions of a shipment run at the same time?

An interaction overview keeps the activity control vocabulary (UML 2.5.1 §17.10.1; Distilled ch. 16): a fork and a join with a join specification stand for a parallel fragment, a decision and merge for an alternative, and a simple cycle for a loop. Here two interaction uses run in parallel, a refused handover loops back through a merge to be tried again, and a note explains the retry rule. Every interaction is a `ref` to its own sequence diagram except the short handover drawn inline.

@overview id=ship-ov title="Shipping an order with parallel interactions" name="Ship order" lifelines=":Warehouse, :Carrier, :Customer"
| initial start |
| ref pick | Pick and pack |
| fork split |
| ref label | Print shipping label |
| ref notify | Tell customer the date |
| join both | label and notice done |
| merge again |
| sd hand | Hand over |
| :Warehouse > :Carrier | handOver(parcel) |
| :Carrier > :Warehouse | signed | return |
| decision taken |
| ref track | Track delivery |
| final end |
| start --> pick |
| pick --> split |
| split --> label |
| split --> notify |
| label --> both |
| notify --> both |
| both --> again |
| again --> hand |
| hand --> taken |
| taken --> track | [signed] |
| taken --> again | [refused] |
| track --> end |
| note n1 | The carrier may refuse a damaged parcel; it is repacked and handed over again. | hand |
