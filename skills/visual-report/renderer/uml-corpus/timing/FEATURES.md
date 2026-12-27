# @timing: notation coverage

Every notation element of UML 2.5.1 timing diagrams (§17.8, Figs. 17.27-17.30) and every situation *UML Distilled*
ch. 17 draws, with the corpus case that shows it. The full (stepped) form is form=state, the compact (hexagon) form is
form=value.

| Element | UML 2.5.1 | Case |
|---|---|---|
| Interaction frame with the `sd` name tab | §17.2.4, Fig. 17.30 | 01-card-access |
| One compartment per lifeline, with its name | §17.8.3 | 01-card-access |
| State or condition timeline (stepped line across named states) | §17.8.3, Fig. 17.27 | 01-card-access, 03-sensor-states, 04-payment-replies |
| State names listed beside the levels, top to bottom | §17.8.3 | 01-card-access |
| General value lifeline (compact form, one hexagon per value) | §17.8.3, Fig. 17.29 | 01-card-access, 02-order-values |
| Value change (crossing of two hexagons) | §17.8.3, Fig. 17.29 | 02-order-values |
| Both forms in one diagram | Distilled ch. 17 | 01-card-access, 05-stress-warehouse |
| Time axis with ticks and the time unit | §17.8.3, Fig. 17.30 | 01-card-access, 02-order-values |
| Tick step chosen from the time span | §17.8.3 | 03-sensor-states |
| Tick grid through the compartments | Fig. 17.30 | 01-card-access |
| Message between lifelines at its send and receive times | §17.8.3, Fig. 17.30 | 01-card-access |
| Message to and from a value lifeline (meets the band edge) | §17.8.3 | 02-order-values |
| Synchronous call (filled head) | §17.4.4 | 01-card-access, 04-payment-replies |
| Asynchronous signal (open head) | §17.4.4 | 01-card-access, 04-payment-replies |
| Reply (dashed, open head) | §17.4.4 | 04-payment-replies |
| An external event arriving as a message | Distilled ch. 17 | 03-sensor-states |
| Duration constraint `{d..3*d}` (dimension line with arrowheads) | §8.4.4, Fig. 17.30 | 01-card-access, 03-sensor-states, 05-stress-warehouse |
| Duration observation `d` | §8.4.4, Fig. 17.30 | 01-card-access, 04-payment-replies, 05-stress-warehouse |
| Time constraint `{t..t+3}` | §8.4.4, Fig. 17.30 | 01-card-access, 02-order-values, 04-payment-replies |
| Time observation `t = now` | §8.4.4, Fig. 17.30 | 01-card-access, 03-sensor-states, 05-stress-warehouse |
| Several annotations over one lifeline (stacked lanes) | §17.8.3 | 01-card-access, 03-sensor-states |
| A diagram near the lifeline budget | renderer budgets | 05-stress-warehouse |
| Lifeline name written vertically | Fig. 17.27 | out of scope: the name stands horizontally above the states, which reads without turning the head |
| Sloped state transitions | tool convention | out of scope: UML 2.5.1 draws a change at an instant; give the in-between state its own name |
| Destruction occurrence (X on the timeline) | §17.4.4 | out of scope: end the lifeline with a final state such as "Destroyed" |
| Lost and found messages, gates, interaction uses | §17.4, §17.7 | out of scope: sequence diagram notation (@sequence) |
