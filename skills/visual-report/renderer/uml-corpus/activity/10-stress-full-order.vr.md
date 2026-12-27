# Does a full order-to-cash flow with 28 nodes still read at a glance?

A stress case near the node and flow budgets (UML 2.5.1 ch. 15-16; Distilled ch. 11): four swimlanes, a credit loop through a merge, a fork into three threads joined again with a join specification, object nodes between lanes, a data store, a send signal and an accept event, a time event, two decisions with [guards] and [else], a flow final and an activity final.

@activity id=o2c title="Order to cash, the whole flow"
| lane cust | Customer |
| lane sales | Sales |
| lane wh | Warehouse |
| lane fin | Finance |
| initial start | | cust |
| action order | Place order | cust |
| action enter | Enter order | sales |
| datastore orders | Orders | sales |
| merge retry | | fin |
| action credit | Check credit | fin |
| decision ok | | fin |
| action ask | Ask for prepayment | sales |
| accept prepaid | Prepayment in | sales |
| action refuse | Refuse order | sales |
| flowfinal lost | | sales |
| fork go | | fin |
| action pick | Pick goods | wh |
| action pack | Pack parcel | wh |
| object parcel | Parcel [packed] | wh |
| action ship | Ship parcel | wh |
| action invoice | Send invoice | fin |
| object bill | Invoice [sent] | fin |
| send confirm | Confirm order | sales |
| action receive | Receive goods | cust |
| action pay | Pay invoice | cust |
| time due | 30 days after invoice | fin |
| action dun | Send reminder | fin |
| join done | paid and delivered | fin |
| action close | Close order | fin |
| final end | | fin |
| start --> order |
| order --> enter |
| enter --> orders |
| orders --> retry |
| retry --> credit |
| credit --> ok |
| ok --> go | [credit ok] |
| ok --> ask | [low credit] |
| ok --> refuse | [else] |
| ask --> prepaid |
| prepaid --> retry |
| refuse --> lost |
| go --> pick |
| go --> invoice |
| go --> confirm |
| pick --> pack |
| pack --> parcel |
| parcel --> ship |
| ship --> receive |
| invoice --> bill |
| bill --> pay |
| receive --> done |
| pay --> done |
| confirm --> done |
| due --> dun |
| dun --> pay |
| done --> close |
| close --> end |
