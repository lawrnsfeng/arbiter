# What does a whole region of the platform look like?

A stress case near the budgets (UML 2.5.1 ch. 19; Distilled ch. 8): devices, a load balancer, two application nodes each with an execution environment and its artifacts, a message broker, a database primary and replica, a deployment specification, «manifest» dependencies to components, communication paths with protocols and multiplicities, an artifact instance (`build-412 : shop.war`, underlined), artifacts listed as text inside a node the way Distilled draws them, and a note.

@deployment id=region title="One region of the platform"
| device phone | : Phone |
| device kiosk | : Kiosk | | {os = Windows IoT} |
| node lb | edge : LoadBalancer |
| node app1 | app-a : AppServer |
| env jvm1 | JVM 21 | app1 |
| artifact war1 | shop.war | jvm1 |
| artifact pay1 | payments.jar | jvm1 |
| node app2 | app-b : AppServer |
| env jvm2 | JVM 21 | app2 |
| artifact war2 | build-412 : shop.war | jvm2 |
| spec tune | jvm-opts.conf | jvm2 | {heap = 8 GB} |
| node mq | mq : Broker |
| env rabbit | RabbitMQ 3.13 | mq |
| node db1 | primary : DbServer |
| node db2 | replica : DbServer | | backup.sh; wal-archive.conf |
| component orders | Orders |
| component payments | Payments |
| note n1 | Both app servers run the same build. |
| phone -- lb | HTTPS | * | 1 |
| kiosk -- lb | HTTPS | * | 1 |
| lb -- app1 | HTTP | 1 | 1 |
| lb -- app2 | HTTP | 1 | 1 |
| app1 -- mq | AMQP |
| app2 -- mq | AMQP |
| app1 -- db1 | JDBC | * | 1 |
| app2 -- db1 | JDBC | * | 1 |
| db1 -- db2 | WAL streaming | 1 | 1 |
| war1 ..> orders | manifest |
| pay1 ..> payments | manifest |
| tune ..> war2 |
| n1 .. lb |
