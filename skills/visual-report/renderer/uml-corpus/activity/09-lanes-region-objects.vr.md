# How do the warehouse and accounts hand work to each other while a cancel can still stop the picking?

A textbook combination (UML 2.5.1 §15.6.4, §16.2.4, §16.12.4; Distilled ch. 11): swimlanes for Sales, Accounts and Warehouse; object flows that cross lanes between pins; an interruptible region inside the Warehouse lane that a "Stop picking" accept event cuts short; and an «iterative» expansion region in Accounts that books one invoice line at a time, fed by a pin marked {stream} (Fig. 16.21).

@activity id=picking-lanes title="Picking with lanes, a cancellable region and an iterative expansion"
| lane sales | Sales |
| lane acc | Accounts |
| lane wh | Warehouse |
| initial start | | sales |
| action take | Take order | sales |
| pin take-out | take | out | order |
| region pickr | | wh |
| action pick | Pick goods | pickr |
| pin pick-in | pick | in | order |
| action pack | Pack parcel | pickr |
| accept stop | Stop picking | pickr |
| action restock | Return goods to shelf | wh |
| flowfinal gone | | wh |
| action dispatch | Dispatch parcel | wh |
| pin dispatch-out | dispatch | out | lines {stream} |
| expansion book | iterative | acc |
| pin book-in | book | in |
| pin book-out | book | out |
| action post | Post invoice line | book |
| action total | Send invoice total | acc |
| final end | | acc |
| start --> take |
| take-out --> pick-in |
| pick --> pack |
| pack --> dispatch |
| stop ~~> restock |
| restock --> gone |
| dispatch-out --> book-in |
| book-in --> post |
| post --> book-out |
| book-out --> total |
| total --> end |
