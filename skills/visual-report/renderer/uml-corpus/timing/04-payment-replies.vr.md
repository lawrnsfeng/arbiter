# Where does a card payment spend its time?

Call messages with filled heads, an asynchronous signal and dashed replies run between three state lifelines (UML 2.5.1 §17.8, §17.4.4). Time observations name two events, and a time constraint relates them. A duration observation measures the issuer's work (Distilled ch. 17).

@timing id=tm-pay-timing title="Card payment" unit=ms tick=100 end=900
| lifeline shop | :Web Shop | state | Idle; Waiting; Done |
| lifeline psp | :Payment Provider | state | Idle; Screening; Authorising |
| lifeline issuer | :Card Issuer | state | Idle; Checking |
| shop @ 0 | Idle |
| shop @ 50 | Waiting |
| shop @ 760 | Done |
| psp @ 0 | Idle |
| psp @ 80 | Screening |
| psp @ 260 | Authorising |
| psp @ 720 | Idle |
| issuer @ 0 | Idle |
| issuer @ 300 | Checking |
| issuer @ 650 | Idle |
| shop@50 > psp@80 | authorise | call |
| psp@260 > issuer@300 | approve | call |
| issuer@650 > psp@690 | approved | reply |
| psp@720 > shop@760 | ok | reply |
| psp@700 > shop@740 | receipt | async |
| time shop | 50 | t1 = now |
| time shop | 760 | {t1..t1+800} |
| duration issuer | 300..650 | d |
