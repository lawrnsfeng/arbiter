# How is the payments service configured where it is deployed?

Node types and deployment specifications (UML 2.5.1 §19.3.4 DeploymentSpecification, Figures 19.7–19.8; §19.2 Node generalization; Distilled ch. 8): a «deployment spec» with its properties sits beside the artifact it configures inside the execution environment and depends on it, node types specialize a common Server node, a «device» with a tagged value hosts an embedded execution environment, and the communication path names its protocol.

@deployment id=pay-spec title="Payments deployment with its specification"
| node server | Server | | {os = Linux} |
| node app | PaymentServer |
| env wildfly | «container» WildFly 31 | app |
| artifact pay | payments.ear | wildfly |
| spec desc | payments-ds.xml | wildfly | {pool.max = 40}; {tx.timeout = 30 s}; {isolation = serializable} |
| node hsm-host | HsmHost |
| device hsm | «device» HSM 7000 | hsm-host | {fips = 140-3 level 3} |
| env fw | Card firmware | hsm |
| artifact keys | keystore.bin | fw |
| desc ..> pay |
| app --\|> server |
| hsm-host --\|> server |
| app -- hsm | PKCS#11 over TLS | 1 | 1..2 |
