# How fast must the cash machine answer, and in which states?

Time and state on lifelines (UML 2.5.1 §8.4 TimeObservation, TimeConstraint, DurationConstraint; §17.2.4 StateInvariant; §17.5 GeneralOrdering): `t=now` observes the send of the card, `{t..t+3}` constrains the arrival of the bank's answer, a duration constraint bounds the bank's round trip in the left gutter, state invariants show the ATM's state and a constraint in braces, a general ordering (dotted, arrow at its middle) says the PIN reaches the ATM before the bank answers, and notes sit on a message and on a lifeline. The ATM asks for the PIN while the bank verifies, so every message is asynchronous.

@sequence id=seq-atm-timing title="Card login timing"
| actor u | User | actor |
| actor atm | :ATM |
| actor bank | :Bank |
| state atm | Idle |
| u > atm | insertCard() | async | card |
| time | t=now |
| atm > bank | verify(card) | async | ask |
| state atm | {pinTries <= 3} |
| atm > u | askPin() | async |
| note | shown at once |
| u > atm | pin | async | pin |
| bank > atm | ok | async | ok |
| time | {t..t+3} | receive |
| order pin ok |
| duration ask ok | {0..2 s} |
| atm > atm | check(pin) |
| state atm | Ready |
| note bank | logs every attempt |
