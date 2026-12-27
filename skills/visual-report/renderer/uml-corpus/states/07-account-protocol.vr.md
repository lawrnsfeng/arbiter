# Which calls may a client make on an Account, and in which state?

A protocol state machine: the `stm` frame carries {protocol} (UML 2.5.1 §14.4.4). Protocol transitions read `[precondition] operation / [postcondition]` and carry no effects. A state invariant follows the state name in brackets. Self transitions stand for calls that keep the state. UML Distilled ch. 10: a state diagram can give the legal call order of a class.

@states id=account-protocol title="The protocol an Account follows" machine=Account protocol=yes
| initial i |
| state pending | Pending |
| state active | Active [balance ≥ 0] |
| state frozen | Frozen |
| state closed | Closed |
| final f |
| i --> pending |
| pending --> active | [kyc ok] verify() / [limit set] |
| pending --> closed | [kyc failed] reject() |
| active --> active | deposit(amt) / [balance up] |
| active --> active | [amt ≤ balance] withdraw(amt) |
| active --> frozen | freeze() |
| frozen --> active | [cleared] unfreeze() |
| active --> closed | [balance = 0] close() |
| closed --> f |
