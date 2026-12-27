# How does a card payment get authorised?

Flat sequence numbers (1, 2, 3 …) as an alternative to nested ones (UML 2.5.1 §17.9.4; Distilled ch. 12). Several messages share one link in both directions, so each direction gets its own arrow with its texts listed in order. Return values are assigned with :=, and links carry role names.

@communication id=comm-payment title="Authorising a card payment"
| lifeline shop | :Web Shop |
| lifeline psp | :Payment Provider |
| lifeline issuer | :Card Issuer |
| lifeline fraud | :Fraud Screen |
| shop > psp | 1 | token := tokenize(card) |
| shop > psp | 2 | auth := authorise(token, amount) |
| psp > fraud | 3 | score := assess(token) |
| psp > issuer | 4 | code := approve(token, amount) |
| issuer > psp | 5 | settled(code) | | async |
| psp > shop | 6 | captured(auth) | | async |
| shop > psp | 7 | capture(auth) |
| psp -- issuer | acquirer |
| psp -- fraud | screener |
