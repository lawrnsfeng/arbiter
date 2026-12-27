# How do orders and invoices travel between the actions that make and use them?

Object flows carry tokens between pins and object nodes (UML 2.5.1 §16.2.4, Fig. 16.4 and 16.6; §15.4.4; Distilled ch. 11 "Pins and Transformations"). Output pins on one action feed input pins on the next; an object node in a [state] stands alone between actions; a «datastore» keeps every token it receives and a «centralBuffer» queues them (Fig. 15.54-15.55). Object flows carry a {weight=n} (§15.2.4, Fig. 15.21), a name, a «transformation» or a {selection} (Fig. 15.16), and an object node shows its {ordering}.

@activity id=objects title="Invoicing with pins and object nodes"
| initial start |
| action take | Take order |
| pin take-out | take | out | order |
| action check | Check credit |
| pin check-in | check | in | order |
| pin check-out | check | out | approved |
| object approved | Order [approved] |
| action bill | Make invoice |
| pin bill-in | bill | in | order |
| pin bill-out | bill | out | invoice |
| buffer queue | Invoices {ordering=FIFO} |
| action post | Post invoices in batch |
| datastore ledger | Ledger |
| action report | Print month report |
| final end |
| start --> take |
| take-out --> check-in |
| check-out --> approved | «transformation» approve(order) |
| approved --> bill-in |
| bill-out --> queue |
| queue --> post | {weight=10} |
| post --> ledger | posting |
| ledger --> report | {selection=this month} |
| report --> end |
