# What does the payments component offer and need, seen from outside?

The black-box view of a component (UML 2.5.1 §11.6.4, Figure 11.39; Distilled ch. 14): the «component» box lists its provided and required interfaces, the classifiers that realize it and the artifact that manifests it in named compartments. Next to it the same interfaces appear in their «interface» box form with operations (§10.4.4): the component realizes the one it provides (dashed line, hollow triangle) and has a «use» dependency on the one it requires. Two classes realize the component (§11.6.3 ComponentRealization), the checkout component depends on it, and a note explains the contract.

@components id=pay-bb title="Payments, black-box view"
| component checkout | Checkout |
| component payments | Payments | | «provided interfaces» PaymentAuth; Refunds; «required interfaces» Ledger; «realizations» CardProcessor; RefundJob; «artifacts» payments.jar |
| interface auth | PaymentAuth | | authorize(o : Order) : AuthCode; capture(c : AuthCode) : Receipt; void(c : AuthCode) |
| interface ledger | Ledger | | post(e : Entry) : EntryId; balance(a : Account) : Money |
| class card | CardProcessor | | - gateway : GatewayClient; + authorize(o : Order) : AuthCode |
| class refund-job | RefundJob | | + run(batch : RefundBatch) |
| note n1 | Every capture posts exactly one ledger entry. |
| checkout ..> payments | use |
| payments -o auth |
| payments -( ledger |
| card ..\|> payments |
| refund-job ..\|> payments |
| n1 .. ledger |
