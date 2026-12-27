# Where can optional steps join the checkout?

One base use case with three extension points (UML 2.5.1 §18.1.3, Fig. 18.3). Three «extend» relations each name their extension point and carry a condition note. Two «include» relations factor out shared steps, and one included use case includes another in a chain (Distilled ch. 9).

@usecases id=uc-checkout title="Checkout with extensions"
| actor buyer | Buyer |
| actor bank | Card Issuer | right | box |
| system shop | Checkout Service |
| usecase checkout | Check Out | shop | before payment; after payment; on failure |
| usecase coupon | Apply Coupon | shop |
| usecase receipt | Email Receipt | shop |
| usecase retry | Retry Payment | shop |
| usecase pay | Take Payment | shop |
| usecase verify | Verify Card | shop |
| buyer -- checkout |
| checkout include pay |
| pay include verify |
| verify --> bank |
| coupon extend checkout | buyer holds a coupon | before payment |
| receipt extend checkout | buyer asked for email | after payment |
| retry extend checkout | card declined | on failure |
