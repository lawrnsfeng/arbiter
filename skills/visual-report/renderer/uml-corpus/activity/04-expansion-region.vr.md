# How is every line of an order checked in parallel?

An expansion region (UML 2.5.1 §16.12.4, Fig. 16.48; Distilled ch. 11 "Expansion Regions") runs its actions once per element of the incoming collection. The input expansion node on its top border splits the order lines; the output expansion node gathers the results. The keyword names the mode: «parallel» here, «iterative» and «stream» in other cases. A pin on the feeding action shows the collection, and a call behavior action with the rake (§16.3.4, Fig. 16.15) delegates the stock check to its own activity.

@activity id=expand title="Checking order lines in an expansion region"
| initial start |
| action load | Load order lines |
| pin load-out | load | out | lines |
| expansion each | parallel | |
| pin lines-in | each | in |
| pin lines-out | each | out |
| call stock | Check stock | each |
| action price | Price line | each |
| decision avail | | each |
| action reserve | Reserve stock | each |
| action back | Back-order line | each |
| merge m | | each |
| action total | Total the order |
| pin total-in | total | in | priced lines |
| final end |
| start --> load |
| load-out --> lines-in |
| lines-in --> stock |
| stock --> avail |
| avail --> reserve | [available] |
| avail --> back | [else] |
| reserve --> m |
| back --> m |
| m --> price |
| price --> lines-out |
| lines-out --> total-in |
| total --> end |
