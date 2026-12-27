# Which interfaces does each port of the payment gateway offer and need?

Ports in depth (UML 2.5.1 §11.3.4, Figures 11.13–11.15; Distilled ch. 13–14): typed ports `name : Type` on every side of a component, a port that both provides and requires interfaces, provided balls and required sockets hanging off ports, an assembly from a port of one component into a port of another, component generalization (§9.9.7) between two adapters, and an instance-level component `: ShopBackend`, underlined.

@components id=gw-ports title="Payment gateway ports"
| component gw | Payment Gateway |
| port api | api : HttpPort | gw |
| port hooks | hooks : HookPort | gw |
| port psp | psp : PspPort | gw |
| component shop | : ShopBackend |
| port pay-out | pay | shop |
| component adapter | PspAdapter |
| component stripe | StripeAdapter |
| interface p-api | PaymentAPI |
| interface p-hook | Webhook |
| interface p-auth | TokenCheck |
| interface p-acq | Acquirer |
| interface p-acq2 | Acquirer |
| interface p-admin | AdminAPI |
| api -o p-api |
| pay-out -( p-api |
| api -( p-auth |
| hooks -o p-hook |
| hooks -o p-admin |
| psp -( p-acq |
| adapter -o p-acq2 |
| stripe --\|> adapter |
