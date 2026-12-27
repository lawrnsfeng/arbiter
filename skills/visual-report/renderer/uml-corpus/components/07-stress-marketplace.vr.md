# How is the whole marketplace platform assembled?

A stress case near the budgets (UML 2.5.1 ch. 11; Distilled ch. 14): two «subsystem» white-box views, nested components, ports with delegation, five assembly connectors, a lone provided ball and a lone required socket, a box-form interface with a realization, component dependencies and notes, all at once.

@components id=market title="Marketplace platform"
| subsystem front | Front Office |
| component portal | Seller Portal | front |
| component catalog | Catalog | front |
| component search | Search | front |
| port f-api | api | front |
| subsystem back | Back Office |
| component orders | Orders | back |
| component billing | Billing | back |
| component payouts | Payouts | back |
| port b-bank | bank | back |
| component identity | «service» Identity |
| component audit | Audit Log |
| interface i-idx | IndexFeed | front |
| interface i-login | Login |
| interface i-order | OrderIntake |
| interface i-bill | Invoicing | back |
| interface i-pay | Settlement | back |
| interface i-pub | PublicAPI |
| interface i-bank | BankTransfer |
| interface i-audit | AuditSink | | write(e : Event) |
| note n1 | Identity is shared by both subsystems. |
| catalog -o i-idx |
| search -( i-idx |
| portal -( i-login |
| identity -o i-login |
| portal -( i-order |
| orders -o i-order |
| orders -( i-bill |
| billing -o i-bill |
| billing -( i-pay |
| payouts -o i-pay |
| f-api -o i-pub |
| f-api --> portal | «delegate» |
| payouts --> b-bank | «delegate» |
| b-bank -( i-bank |
| audit -o i-audit |
| orders -( i-audit |
| billing ..> audit | use |
| n1 .. identity |
