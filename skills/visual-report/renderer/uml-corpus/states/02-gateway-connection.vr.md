# How does a payment gateway connection decide, retry and give up?

A choice pseudostate evaluates its guards after the do-activity completes, with an [else] branch (UML 2.5.1 §14.2.4.6). A junction merges two transitions into one shared segment with an effect. Events: two triggers on one transition, time events after(…) and at(…), a change event when(…) (§13.3.4). Internal transitions and a self transition keep the state (§14.2.4.8). The machine ends in a final state (§14.2.4.5) or a terminate pseudostate. UML Distilled ch. 10, guards and activity states.

@states id=gateway-link title="Payment gateway connection"
| initial i |
| state idle | Idle |
| state connecting | Connecting |
| connecting | entry / open socket |
| connecting | do / TLS handshake |
| choice ok |
| state online | Online |
| online | heartbeat / reset timer |
| online | send(req) / queue request |
| junction lost |
| state backoff | Backing off |
| backoff | entry / retries++ |
| state failed | Failed |
| final closed |
| terminate kill |
| i --> idle |
| idle --> connecting | connect(host) |
| connecting --> ok |
| ok --> online | [handshake ok] |
| ok --> backoff | [else] |
| online --> online | ping / pong |
| online --> lost | drop, after(30 s) |
| connecting --> lost | after(10 s) |
| lost --> backoff | / close socket |
| backoff --> connecting | after(2ⁿ s) [retries < 5] |
| backoff --> failed | when(retries ≥ 5) |
| failed --> idle | reset |
| online --> closed | close |
| failed --> kill | fatal / abort process |
| idle --> closed | at(02:00) / shut down |
