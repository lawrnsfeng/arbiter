# How does a card payment pass from the shop to the bank, left to right?

Horizontal swimlanes (UML 2.5.1 §15.6.4, Fig. 15.70): with flow=right the flow runs left to right and the partitions become rows with their names in a header column. Fork and join bars stand upright, the decision branches up and down with [guards], and the gateway asks for a fraud score with a send signal action (§16.3.4, Fig. 16.18) while the bank holds the funds.

@activity id=payment title="Card payment through shop, gateway and bank" flow=right
| lane shop | Shop |
| lane gate | Gateway |
| lane bank | Card bank |
| initial start | | shop |
| action submit | Submit card details | shop |
| fork split | | gate |
| send fraud | Request fraud score | gate |
| action hold | Place funds on hold | bank |
| join both | | gate |
| decision ok | | gate |
| action capture | Capture payment | bank |
| action decline | Show decline | shop |
| final end | | shop |
| start --> submit |
| submit --> split |
| split --> fraud |
| split --> hold |
| fraud --> both |
| hold --> both |
| both --> ok |
| ok --> capture | [score < 40] |
| ok --> decline | [else] |
| capture --> end |
| decline --> end |
