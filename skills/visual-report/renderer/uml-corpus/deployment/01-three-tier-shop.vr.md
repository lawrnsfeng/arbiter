# Where does each part of the shop run, from the phone to the database?

A multi-tier deployment (UML 2.5.1 §19.2–19.3, Figures 19.2–19.5; Distilled ch. 8): «device» nodes for the clients, server nodes holding «executionEnvironment» nodes nested two deep (a JVM holding a servlet container), artifacts deployed by nesting them inside the environment that runs them, and communication paths labelled with their protocol and the multiplicity at each end. Instance-level nodes (`name : Type`) are underlined; tagged values sit under the node name.

@deployment id=shop-tiers title="The shop's three tiers"
| device phone | : Phone | | {os = Android 15} |
| device desk | : Desktop | | {browser = any} |
| node lb | lb01 : LoadBalancer |
| node web | web01 : WebServer |
| env nginx | «container» nginx | web |
| artifact static | storefront.js | nginx |
| node app | app01 : AppServer | | {cpu = 8}; {ram = 32 GB} |
| env jvm | JVM 21 | app |
| env tomcat | «container» Tomcat 10 | jvm |
| artifact war | shop.war | tomcat |
| artifact jar | payments.jar | tomcat |
| node db | db01 : DbServer |
| env pg | «database» PostgreSQL 16 | db |
| artifact schema | schema.sql | pg |
| phone -- lb | HTTPS | * | 1 |
| desk -- lb | HTTPS | * | 1 |
| lb -- web | HTTP | 1 | 2..4 |
| web -- app | AJP | * | 1..* |
| app -- db | JDBC | 1..* | 1 |
