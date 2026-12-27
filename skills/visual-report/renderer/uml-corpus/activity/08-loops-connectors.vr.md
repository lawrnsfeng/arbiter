# How does a long picking flow loop and continue on the next sheet?

Loops in an activity are a decision flowing back to a merge (UML 2.5.1 §15.3.4, Fig. 15.40; Distilled ch. 11). The decision here also has a «decisionInput» behavior shown in a note (Fig. 15.41). Connectors (§15.2.4, Fig. 15.6 and 15.19) split one long flow in two: the flow into the circle "A" continues from the other circle "A", as on a page break. A {weight=all} edge takes every waiting token at once (Fig. 15.21).

@activity id=picking title="Picking with a retry loop and a connector"
| initial start |
| action list | Print pick list |
| merge next |
| action pick | Pick one line |
| decision more | count of open lines |
| connector a1 | A |
| connector a2 | A |
| action pack | Pack the parcel |
| decision weight | |
| action split | Split into two parcels |
| merge go |
| action label | Print shipping label |
| final end |
| start --> list |
| list --> next |
| next --> pick |
| pick --> more |
| more --> next | [lines left] |
| more --> a1 | [none left] |
| a2 --> pack | {weight=all} |
| pack --> weight |
| weight --> split | [over 30 kg] |
| weight --> go | [else] |
| split --> go |
| go --> label |
| label --> end |
