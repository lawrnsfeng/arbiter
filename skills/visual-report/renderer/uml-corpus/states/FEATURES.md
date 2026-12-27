# @states: UML 2.5.1 state machine notation coverage

Every notation element of UML 2.5.1 ch. 14 (StateMachines; notation in §14.2.4, protocol machines in §14.4.4, events
in §13.3.4) and every situation of *UML Distilled* (3rd ed.) ch. 10, with the corpus case that shows it.

## States

| Element | Spec | Case |
| --- | --- | --- |
| Simple state: rounded rectangle, name compartment | §14.2.4.4 | every case, e.g. 02-gateway-connection |
| Internal behaviour compartment: `entry / action` | §14.2.4.4 | 05-library-loan, 01-order-lifecycle, 10-card-session |
| `exit / action` | §14.2.4.4 | 05-library-loan, 08-signup-wizard, 10-card-session |
| `do / activity` | §14.2.4.4 | 05-library-loan, 02-gateway-connection, 04-payment-flow |
| Internal transition `event [guard] / effect` (drawn in the compartment, never as a line) | §14.2.4.4 | 05-library-loan, 02-gateway-connection, 10-card-session |
| Internal transition on a time event | §14.2.4.4, §13.3.4 | 05-library-loan |
| Deferred event `event / defer` | §14.2.4.8.6 | 05-library-loan, 01-order-lifecycle |
| Composite state: name compartment, decomposition compartment | §14.2.4.4 | 08-signup-wizard, 09-order-returns-stress |
| Composite state with its own internal behaviours | §14.2.4.4 | 01-order-lifecycle, 08-signup-wizard, 10-card-session |
| Composite states nested three levels deep | §14.2.4.4 | 08-signup-wizard |
| Orthogonal composite: regions split by dashed lines | §14.2.4.3 | 01-order-lifecycle (2 regions), 06-shipment-fork (3 regions) |
| Region names | §14.2.4.3 | 01-order-lifecycle, 06-shipment-fork |
| Each region with its own initial pseudostate | §14.2.4.3 | 01-order-lifecycle, 06-shipment-fork |
| Region final states and the composite's completion transition | §14.2.4.5 | 06-shipment-fork |
| Submachine state `name : Machine` with the submachine icon | §14.2.4.4 | 03-checkout-submachine |
| State list notation (one symbol naming several states) | §14.2.4.4.3 | 09-order-returns-stress |
| State invariant `Name [invariant]` | §14.4.4 | 07-account-protocol |
| Final state (bullseye) | §14.2.4.5 | 02-gateway-connection, 05-library-loan, 06-shipment-fork |

## Pseudostates and connection points

| Element | Spec | Case |
| --- | --- | --- |
| Initial pseudostate (filled dot) | §14.2.4.6 | every case except 04-payment-flow |
| Initial transition carrying only an effect `/ action` | §14.2.4.6 | 10-card-session |
| Terminate (X) | §14.2.4.6 | 02-gateway-connection |
| Choice (diamond) with [guards] and one [else] | §14.2.4.6 | 02-gateway-connection, 04-payment-flow, 05-library-loan, 09-order-returns-stress |
| Junction (small filled dot) merging transitions | §14.2.4.6 | 02-gateway-connection |
| Shallow history `H` | §14.2.4.6 | 01-order-lifecycle, 08-signup-wizard |
| History default transition | §14.2.4.6 | 08-signup-wizard |
| Deep history `H*` | §14.2.4.6 | 01-order-lifecycle |
| Fork bar splitting into regions | §14.2.4.6 | 01-order-lifecycle, 06-shipment-fork |
| Join bar merging regions | §14.2.4.6 | 01-order-lifecycle |
| Entry point (circle on a composite border) | §14.2.4.6 | 10-card-session |
| Exit point (circled X on a composite border) | §14.2.4.6 | 10-card-session |
| Entry and exit points on the state machine frame | §14.2.4.6, §14.2.4.1 | 04-payment-flow |
| Connection point references on a submachine state | §14.2.4.7 | 03-checkout-submachine |

## Transitions and events

| Element | Spec | Case |
| --- | --- | --- |
| Transition label `trigger(params) [guard] / effect` | §14.2.4.8 | 01-order-lifecycle, 09-order-returns-stress |
| Several triggers on one transition `a, b` | §14.2.4.8 | 02-gateway-connection, 04-payment-flow, 09-order-returns-stress |
| Effect-only transition `/ action` | §14.2.4.8 | 02-gateway-connection, 10-card-session |
| Self transition | §14.2.4.8 | 01-order-lifecycle, 02-gateway-connection, 07-account-protocol, 09-order-returns-stress |
| Completion transition (no trigger, fires when the state's behaviour or regions finish) | §14.2.4.8 | 03-checkout-submachine, 05-library-loan, 06-shipment-fork |
| Relative time event `after(…)` | §13.3.4 | 01-order-lifecycle, 02-gateway-connection, 09-order-returns-stress |
| Absolute time event `at(…)` | §13.3.4 | 02-gateway-connection |
| Change event `when(…)` | §13.3.4 | 02-gateway-connection, 05-library-loan, 09-order-returns-stress |
| Any-receive trigger `all` | §13.3.4 | 10-card-session |
| Transition to a composite's border (default entry) | §14.2.4.8 | 06-shipment-fork, 08-signup-wizard, 10-card-session |
| Transition into a nested substate (explicit entry across borders) | §14.2.4.8 | 08-signup-wizard |
| Transition from a nested substate across borders (explicit exit) | §14.2.4.8 | 08-signup-wizard, 09-order-returns-stress, 10-card-session |
| Group transition from a composite's border | §14.2.4.8 | 06-shipment-fork, 08-signup-wizard, 09-order-returns-stress |
| Local transition from a composite's border to its own substate | §14.2.4.9 | 10-card-session |
| Protocol state machine `{protocol}` | §14.4.4 | 07-account-protocol |
| Protocol transition `[pre] operation / [post]` | §14.4.4 | 07-account-protocol |

## Diagram

| Element | Spec | Case |
| --- | --- | --- |
| `stm` frame with the machine name | §14.2.4.1, Annex A | 04-payment-flow, 07-account-protocol |
| Note attached to a state | §7.2.4 | 03-checkout-submachine, 09-order-returns-stress |
| Stress at the soft budget (15 elements, 20 transitions) | budgets | 09-order-returns-stress |

## UML Distilled ch. 10 situations

| Situation | Case |
| --- | --- |
| A simple state machine with guards, self transitions and a final state | 02-gateway-connection |
| Internal activities: entry, exit, internal events | 05-library-loan |
| Activity states: `do` with a completion transition | 05-library-loan, 02-gateway-connection |
| Superstates sharing a transition from their border | 08-signup-wizard, 06-shipment-fork |
| Concurrent (orthogonal) states | 01-order-lifecycle, 06-shipment-fork |
| History pseudostate resuming a superstate | 01-order-lifecycle, 08-signup-wizard |
| A state diagram as the call protocol of a class | 07-account-protocol |

## Out of scope

| Element | Reason |
| --- | --- |
| Transition-oriented notation: action boxes, signal send and receipt pentagons on transitions (§14.2.4.8.1–5) | A rare alternative to the label; Distilled does not use it. Write the effect as text, e.g. `/ send Shipped`. |
| `«statemachine»` classifier rectangle (§14.2.4.2) | A class-diagram element; it belongs to the class diagram directive. |
| Composite icon on a state whose decomposition is hidden (§14.2.4.4) | Hide a decomposition with a submachine state, which carries the same icon, and draw the submachine in its own diagram. |
| Name in a tab on top of a composite (alternative to the name compartment, §14.2.4.4) | Equivalent notation; the name compartment is the one used throughout. |
| State machine redefinition `{extended}`, inherited elements drawn dashed (§14.3.4) | Needs a model of machine inheritance the draft language does not carry; rare outside tool exports. |
| Implementing state diagrams: nested switch, State pattern, state tables (Distilled ch. 10) | Code and tables, not diagram notation. |
