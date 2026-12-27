# Which department and which site does each step of a return happen in?

Partitions nest and cross (UML 2.5.1 §15.6.4, Fig. 15.66-15.67 and 15.72; Distilled ch. 11 "Partitions"): the Store lane holds two inner lanes, Front desk and Back office, and the bands Day 1 and Day 2 cut every lane into rows, so each action sits in one cell of a two-dimensional grid. Flows cross lanes and bands, a decision loops an unclear inspection back through a merge, and a note carries a «localPostcondition» (§16.2.4, Fig. 16.3).

@activity id=returns title="Product returns in a two-dimensional partition"
| lane customer | Customer |
| lane store | Store |
| lane desk | Front desk | store |
| lane office | Back office | store |
| lane maker | Manufacturer |
| band day1 | Day 1 |
| band day2 | Day 2 |
| initial start | | customer, day1 |
| action bring | Bring item back | customer, day1 |
| action log | Log the return | desk, day1 |
| merge again | | office, day1 |
| action inspect | Inspect item | office, day1 |
| decision fault | | office, day1 |
| action refund | Refund customer | desk, day2 |
| action claim | Claim warranty | maker, day2 |
| action credit | Credit the store | maker, day2 |
| action collect | Collect refund | customer, day2 |
| final end | | customer, day2 |
| start --> bring |
| bring --> log |
| log --> again |
| again --> inspect |
| inspect --> fault |
| fault --> again | [unclear] |
| fault --> refund | [faulty] |
| fault --> claim | [maker fault] |
| claim --> credit |
| refund --> collect |
| collect --> end |
| note post | «localPostcondition» the item is in the return cage | log |
