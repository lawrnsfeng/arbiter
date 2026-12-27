# @deployment: notation coverage

Every notation element of UML 2.5.1 ch. 19 (deployments) and every situation of *UML Distilled* ch. 8 (deployment
diagrams), with the case that shows it. Covered: 24. Out of scope: 5.

| Notation (UML 2.5.1 section) | Row syntax | Case |
|---|---|---|
| Node as a 3-D box (§19.2.4, Fig. 19.2) | `node <id>` | 01–05 |
| «device» node (§19.2.3) | `device <id>` | 01, 03, 04, 05 |
| «executionEnvironment» node (§19.2.3) | `env <id>` | 01, 03, 04, 05 |
| Stereotype replacing the default keyword (`«container»`, `«os»`, `«pod»`) | label `«container» Tomcat 10` | 01, 03, 04 |
| Nodes nested in nodes (§19.2.4, Fig. 19.4) | `in` cell | 01, 03, 04, 05 |
| Execution environments nested several deep | `in` cell | 01, 04 |
| Instance-level node `name : Type`, underlined (§19.2.4) | label `web01 : WebServer` or `: Phone` | 01, 04, 05 |
| Tagged values under the node name `{os = Linux}` (Distilled ch. 8) | properties `{a = b}; {c = d}` | 01, 02, 03, 04, 05 |
| Artifacts listed as text inside a node (Distilled ch. 8) | properties `backup.sh; wal-archive.conf` | 05 |
| Artifact with «artifact» and the document icon (§19.3.4, Fig. 19.5) | `artifact <id>` | 01–05 |
| Artifact instance, underlined | label `build-412 : shop.war` | 05 |
| Artifact nested in an artifact (§19.3.3) | `artifact <id> \| … \| <artifact>` | 02 |
| Deployment by nesting the artifact in its node (§19.3.4, Fig. 19.4) | `in` cell | 01, 03, 04, 05 |
| Deployment as a «deploy» dependency (§19.3.4, Fig. 19.6) | `a ..> node \| deploy` | 02 |
| Manifestation «manifest» to a component (§19.4, Fig. 19.9) | `a ..> component \| manifest` | 02, 05 |
| One artifact manifesting several components | two `..>` rows | 02 |
| Component box as the manifestation target | `component <id>` | 02, 05 |
| Deployment specification «deployment spec» with properties (§19.3.4, Fig. 19.7) | `spec <id> \| … \| … \| {a = b}` | 03, 05 |
| Deployment specification depending on the artifact it configures (Fig. 19.8) | `spec ..> artifact` | 03, 05 |
| Communication path (§19.2.4) | `a -- b` | 01, 03, 04, 05 |
| Protocol label on a communication path | relation label | 01, 03, 04, 05 |
| Multiplicities at the ends of a communication path | `tail` / `head` cells | 01, 03, 04, 05 |
| Node generalization (§19.2.3) | `a --\|> b` | 03 |
| Notes attached to elements (§7.2.4) | `note <id>` + `n .. x` | 02, 05 |

## Out of scope

| Notation | Reason |
|---|---|
| Deployment specification attached to the «deploy» arrow itself (Fig. 19.8, variant) | lines cannot end on lines in this renderer; the spec sits beside its artifact and depends on it, the spec's other form. |
| Custom node icons (a picture of a phone or server) | the stereotype keyword carries the meaning without images, which the house style forbids. |
| Artifact properties as a compartment list of operations | artifacts in Distilled show only names; `compartments` still accepts lines if needed. |
| Composition/aggregation diamonds between nodes | Distilled draws nesting instead; nest with `in`. |
| Deployment target as a property `name : Node` inside a part | composite-structure deployment is rare; use instance-level nodes. |
