# How does checkout hand payment to a reusable submachine?

A submachine state `name : Machine` carries the submachine icon (UML 2.5.1 §14.2.4.4). Two entry point references on its border start it; an exit point reference or its completion leaves it (§14.2.4.7). A note explains where the submachine is drawn. UML Distilled ch. 10 hides a superstate's detail the same way; the next case draws the submachine.

@states id=order-checkout title="Checkout delegates payment to a submachine"
| initial i |
| state cart | Reviewing cart |
| state choose | Choosing method |
| choose | entry / list saved cards |
| state pay | Pay : PaymentFlow |
| entry-point card | card | pay |
| entry-point wallet | wallet | pay |
| exit-point declined | declined | pay |
| state confirmed | Confirmed |
| confirmed | entry / email receipt |
| state retry | Payment failed |
| retry | entry / show the reason |
| final done |
| note n1 | PaymentFlow is drawn as its own machine, with the same entry and exit points. | pay |
| i --> cart |
| cart --> choose | checkout |
| choose --> card | pick card |
| choose --> wallet | pick wallet |
| pay --> confirmed |
| declined --> retry |
| retry --> choose | try again |
| retry --> done | give up |
| confirmed --> done |
