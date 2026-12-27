# Which artifacts carry which components, and where are they deployed?

Deployment shown with dependencies instead of nesting (UML 2.5.1 §19.3.4, Figure 19.6; §19.4 manifestation, Figure 19.9; Distilled ch. 8): artifacts outside their nodes are deployed with a «deploy» dependency, each artifact manifests the components it carries with a «manifest» dependency, one artifact carries two components, one artifact nests the library artifact it bundles (§19.3.3), and a note explains the release rule.

@deployment id=deploy-manifest title="Artifacts, components and nodes"
| node app | AppServer | | {replicas = 3} |
| node worker | BatchWorker |
| artifact war | shop.war |
| artifact jar | payments.jar |
| artifact cron | jobs.jar |
| artifact sdk | stripe-sdk.jar | jar |
| component orders | Orders |
| component cart | Cart |
| component payments | Payments |
| component refunds | RefundJob |
| note n1 | jobs.jar ships with every release of payments.jar. |
| war ..> app | deploy |
| jar ..> app | deploy |
| cron ..> worker | deploy |
| war ..> orders | manifest |
| war ..> cart | manifest |
| jar ..> payments | manifest |
| cron ..> refunds | manifest |
| n1 .. cron |
