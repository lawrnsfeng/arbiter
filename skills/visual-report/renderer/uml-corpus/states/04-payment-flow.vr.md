# What does the PaymentFlow submachine do between its entry and exit points?

A state machine diagram in an `stm` frame (UML 2.5.1 §14.2.4.1, Annex A). Entry points and an exit point sit on the frame border (§14.2.4.6). A do-activity completes and fires a choice with three guarded branches, one of them [else]. One transition has two triggers, one a time event. The final state completes the submachine state that runs this machine. UML Distilled ch. 10.

@states id=payment-flow title="PaymentFlow, the submachine behind Pay" machine=PaymentFlow
| entry-point card | card |
| entry-point wallet | wallet |
| exit-point declined | declined |
| state tokenising | Tokenising wallet |
| state authorising | Authorising |
| authorising | do / call the acquirer |
| choice result |
| state challenge | 3-D Secure challenge |
| challenge | entry / open bank page |
| state captured | Captured |
| captured | entry / capture funds |
| final done |
| card --> authorising |
| wallet --> tokenising |
| tokenising --> authorising | token ok |
| authorising --> result |
| result --> captured | [approved] |
| result --> challenge | [needs 3DS] |
| result --> declined | [else] |
| challenge --> authorising | passed |
| challenge --> declined | failed, after(5 min) |
| captured --> done |
