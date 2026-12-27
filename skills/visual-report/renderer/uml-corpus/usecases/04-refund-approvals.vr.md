# Who may approve a refund, and how often?

Actor generalization over three levels and use case generalization (UML 2.5.1 §18.1.3, §9.9.7). Associations carry multiplicities at both ends, and one association is navigable toward a notified actor. A use case stands outside any subject, and notes attach to a use case and to the subject (Distilled ch. 9).

@usecases id=uc-refunds title="Refund approvals"
| actor agent | Support Agent |
| actor lead | Team Lead |
| actor manager | Finance Manager |
| actor employee | Employee |
| actor customer | Customer | right |
| actor ledger | General Ledger | right | box |
| system desk | Refund Desk |
| usecase request | Request Refund | desk |
| usecase approve | Approve Refund | desk | | abstract |
| usecase small | Approve Small Refund | desk |
| usecase large | Approve Refund Over the Limit | desk |
| usecase audit | Audit Refunds |
| note n1 | Large means over 500 EUR; a second manager must co-sign. | large |
| note n2 | Runs as one service in the EU region. | desk |
| lead --\|> agent |
| manager --\|> lead |
| agent --\|> employee |
| customer -- request | 1 | 0..* |
| agent -- request |
| agent -- small | 1 | 0..* |
| manager -- large | 2 | 0..* |
| small --\|> approve |
| large --\|> approve |
| approve --> ledger |
| manager -- audit |
