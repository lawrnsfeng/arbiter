# How does a hotel booking travel through eight objects?

A stress case at the message budget (UML 2.5.1 §17.9; Distilled ch. 12). Eight lifelines exchange fourteen messages with three levels of nesting, two concurrent threads, an iteration, a guard and asynchronous notifications.

@communication id=comm-booking title="Booking a hotel room"
| lifeline guest | :Guest | actor |
| lifeline app | :Booking App |
| lifeline search | :Room Search |
| lifeline room | r:Room |
| lifeline rate | :Rate Plan |
| lifeline book | b:Booking |
| lifeline pay | :Payment Service |
| lifeline mail | :Notifier |
| guest > app | 1 | find(dates) |
| app > search | 1.1 | rooms := available(dates) |
| search > room | 1.1.1 | free := isFree(dates) | *[r=1..n] |
| search > rate | 1.1.2 | price := quote(r, dates) | [free] |
| guest > app | 2 | choose(r) |
| app > book | 2.1 | b := create(r, dates) |
| book > room | 2.1.1 | hold(dates) |
| book > pay | 2.1.2 | ok := charge(deposit) |
| book > book | 2.1.3 | confirm() | [ok] |
| book > mail | 2.2a | sendConfirmation() | | async |
| book > rate | 2.2b | recordStay() | | async |
| app > guest | 3 | booked(b) | | async |
| pay > mail | 2.1.2.1 | receipt() | | async |
| mail > guest | 4 | email(b) | | async |
