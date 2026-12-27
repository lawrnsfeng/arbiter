# How does an order move between the customer, sales and the warehouse?

Swimlanes are activity partitions (UML 2.5.1 §15.6.4, Fig. 15.70; Distilled ch. 11 "Partitions"): every action sits in the lane of the party that performs it and the lanes span the whole flow; the customer lane is marked «external». The flow starts at an initial node, branches at a decision with [guards] and [else], runs two threads in parallel between a fork and a join with a join specification (§15.3.4, Fig. 15.30), and ends at an activity final; a rejected order ends only its own thread at a flow final (Fig. 15.28).

@activity id=fulfil title="Order fulfilment across three parties"
| lane cust | «external» Customer |
| lane sales | Sales |
| lane stock | Warehouse |
| initial start | | cust |
| action place | Place order | cust |
| action receive | Receive order | sales |
| decision ok | | sales |
| action reject | Send rejection | sales |
| action read | Read rejection | cust |
| flowfinal drop | | cust |
| fork split | | sales |
| action bill | Send invoice | sales |
| action pay | Pay invoice | cust |
| action pick | Pick items | stock |
| action ship | Ship order | stock |
| join both | paid and shipped | sales |
| action close | Close order | sales |
| final end | | sales |
| start --> place |
| place --> receive |
| receive --> ok |
| ok --> split | [in stock] |
| ok --> reject | [else] |
| reject --> read |
| read --> drop |
| split --> bill |
| split --> pick |
| bill --> pay |
| pick --> ship |
| pay --> both |
| ship --> both |
| both --> close |
| close --> end |
