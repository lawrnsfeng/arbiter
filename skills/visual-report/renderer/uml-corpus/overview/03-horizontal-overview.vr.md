# How does a login reach a session, left to right?

An interaction overview laid out left to right (flow=right), mixing inline interactions and interaction uses (UML 2.5.1 §17.10.1, Fig. 17.27; Distilled ch. 16). Each inline `sd` frame draws its lifelines and messages as a small sequence diagram: a synchronous call has a filled head, an asynchronous message an open head and a reply a dashed line (§17.4.4). A flow final ends the failed branch without ending the whole interaction, and the interaction use passes an argument and keeps the return value: session = Open(user) (§17.7.4).

@overview id=login-ov title="Signing in, as a left-to-right overview" name="Sign in" lifelines=":Browser, :Auth, :Store" flow=right
| initial start |
| sd ask | Ask |
| :Browser > :Auth | login(user, pw) |
| :Auth > :Store | findUser(user) |
| :Store > :Auth | row | return |
| decision ok |
| ref session | session = Open(user) |
| sd deny | Deny |
| :Auth > :Browser | 401 | async |
| flowfinal stop |
| final end |
| start --> ask |
| ask --> ok |
| ok --> session | [match] |
| ok --> deny | [else] |
| deny --> stop |
| session --> end |
