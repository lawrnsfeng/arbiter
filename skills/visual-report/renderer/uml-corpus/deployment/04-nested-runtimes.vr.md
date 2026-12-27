# What runs inside what on one Kubernetes worker?

Deeply nested execution environments (UML 2.5.1 §19.2.3 ExecutionEnvironment, Figure 19.4; Distilled ch. 8): one worker node holds an operating system, which holds a container runtime, which holds a pod, which holds two containers, a JVM with the shop's artifact and a sidecar proxy with its config; stereotypes such as «os» and «pod» replace the default «executionEnvironment», and the instance name is underlined.

@deployment id=k8s-node title="One Kubernetes worker, nested"
| device client | : Browser |
| node worker | node-7 : K8sWorker | | {zone = eu-west-1a} |
| env os | «os» Ubuntu 24.04 | worker |
| env runtime | «runtime» containerd | os |
| env pod | «pod» checkout-7f9c | runtime |
| env jvm | «container» Temurin JVM | pod |
| artifact app | checkout.jar | jvm |
| env proxy | «container» Envoy | pod |
| artifact cfg | envoy.yaml | proxy |
| node db | : CloudSQL |
| client -- proxy | HTTPS | * | 1 |
| proxy -- jvm | HTTP/2 | 1 | 1 |
| jvm -- db | TLS 1.3 | * | 1 |
