# Does a six-lifeline return flow with nesting still read cleanly?

Stress case near the budgets (six lifelines, sixteen messages and fragment rows, fragments two deep): long operation names with arguments, a stick-figure actor, a lifeline created mid-diagram and deleted at the end (UML 2.5.1 §17.4.3), a self call, a loop nested in an alt operand (§17.6.3), an asynchronous rejection, replies with values, and a note on the final message.

@sequence id=seq-returns-stress title="Return a damaged item"
| actor cust | Customer | actor |
| actor portal | portal:ReturnsPortal |
| actor rma | rma:ReturnAuthorization |
| actor wh | :Warehouse |
| actor pay | :PaymentProcessor |
| actor mail | :Notifier |
| cust > portal | requestReturn(orderId, reason) |
| portal > rma | new(orderId) | create |
| portal > rma | validateEligibility() |
| rma > rma | withinReturnWindow() |
| alt | eligible |
| loop | for each damaged item |
| rma > wh | expectParcel(sku, quantity) |
| wh > rma | parcelLabel | return |
| end |
| rma > pay | refund(amountDue) |
| pay > rma | refundReference | return |
| else | outside return window |
| rma > mail | sendRejection(customer) | async |
| end |
| rma > portal | decision | return |
| portal > cust | label or rejection | return |
| portal > rma | archive() | delete |
| note | archived after 90 days |
