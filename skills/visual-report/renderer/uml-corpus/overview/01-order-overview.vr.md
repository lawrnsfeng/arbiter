# How do the order interactions fit together from browsing to delivery?

An interaction overview diagram (UML 2.5.1 §17.10.1, Fig. 17.27; Distilled ch. 16) is an activity whose nodes are interactions. The whole diagram sits in an `sd` frame whose heading lists the lifelines it covers. Interaction uses are `ref` frames pointing at other sequence diagrams (§17.7.4); an inline interaction is a small `sd` frame with its own lifelines and messages. Control flow between them uses the activity notation: initial node, decision with [guards], merge and activity final, and a duration constraint {0..5 min} sits on the flow it bounds (§8.4).

@overview id=order-ov title="Placing an order, as an interaction overview" name="Place order" lifelines=":Customer, :Shop, :Bank"
| initial start |
| ref browse | Browse catalogue |
| sd pay | Pay by card |
| :Customer > :Shop | checkout(cart) |
| :Shop > :Bank | authorise(card, total) |
| :Bank > :Shop | approved | return |
| :Shop > :Customer | receipt | return |
| decision ok |
| ref ship | Ship order |
| sd retry | Card declined |
| :Shop > :Customer | declined(reason) | async |
| merge done |
| final end |
| start --> browse |
| browse --> pay | {0..5 min} |
| pay --> ok |
| ok --> ship | [approved] |
| ok --> retry | [else] |
| ship --> done |
| retry --> done |
| done --> end |
