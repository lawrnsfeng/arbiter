# How does a card terminal enter a session by its border points and restart PIN entry from inside?

A composite state has an entry point and an exit point on its border (UML 2.5.1 §14.2.4.6). A swipe enters through the entry point; three wrong PINs leave through the exit point. A local transition runs from the composite's own border to a substate without leaving the composite (§14.2.4.9). The initial transition carries an effect only. The composite logs every event with the any-receive trigger `all` (§13.3.4). UML Distilled ch. 10.

@states id=card-session title="A card terminal reads, verifies and authorises"
| initial i |
| state idle | Idle |
| state session | Card session |
| session | entry / lock the keypad |
| session | all / log the event |
| session | exit / eject card |
| entry-point fallback | fallback | session |
| exit-point blocked | blocked | session |
| initial s0 | | session |
| state reading | Reading chip | session |
| state pin | PIN entry | session |
| pin | key(d) / mask digit |
| state swipe | Swipe read | session |
| state online | Authorising |
| online | do / ask the issuer |
| final done |
| i --> idle | / run self test |
| idle --> session | card inserted |
| idle --> fallback | card swiped |
| fallback --> swipe |
| s0 --> reading |
| reading --> pin | chip ok |
| session --> pin | clear |
| pin --> blocked | wrong pin [tries = 3] |
| blocked --> idle | / alert the bank |
| swipe --> online | read ok |
| pin --> online | pin ok |
| online --> done | approved |
| online --> idle | declined |
