@meta kind=implementation repo=acme/shop base=main head=feature date=2026-12-11 sample=true

# Cart totals now round per line

Cart totals round each line before summing, so the cart and the invoice agree to the cent. Checkout gained a step file. One check is left for you.

- The invoice service already rounded per line; the cart did not.
- `src/old.js` had no callers left and is removed.
- The helper module is renamed to match what it holds.

@status state=partial label="Rounding done; checkout not wired" next="Wire src/checkout.js into the cart page"

@needs
| check | Open a cart with three items | Totals change by at most one cent per line | #verification |
| decide | Keep the 1-cent tolerance? | Finance asked for exact match | #trace |

@stats
| Tests | 212 passed | 0 failed | done | +6 vs main | 190,198,204,206,212 |
| Files changed | 5 | from git |
| Lines | +15 −4 | from git |

## What changed? {#changes}

@changes
| src/cart.js | Lines 5–7 round before summing. |
| src/checkout.js | New: the step list for checkout. |
| src/old.js | Removed; no callers left. |
| src/helpers.js | Renamed from `src/util.js`. |

The rounding change sits in ==three lines of `src/cart.js`==:

@diff path=src/cart.js lines=4:8

## Which requirements are met? {#trace}

@trace
| R1 | Each line rounds before the total sums | met | `src/cart.js:5` | `cart.test.js` |
| R2 | Cart and invoice agree to the cent | at-risk | `src/cart.js:5-7` | not run against the invoice service |
| R3 | Checkout shows its steps | not-met | `src/checkout.js` | none yet |

## How was it checked? {#verification}

@facts
| Command | `npm test` |
| Result | 212 passed, 0 failed, 41 s |
| Node | 24.19.0 |

```text
$ npm test
ℹ tests 212
ℹ pass 212
ℹ fail 0
```

@source id=cart title="Cart rounding" path=src/cart.js lines=4:8

@code source=cart language=js mark=5

@json title="Cart the check used (three items)"
```json
{"currency": "EUR", "lines": [{"sku": "A-100", "qty": 3, "unit": 0.333, "total": 1.0}, {"sku": "B-200", "qty": 1, "unit": 2.5, "total": 2.5}, {"sku": "C-300", "qty": 2, "unit": 0.125, "total": 0.25}], "total": 3.75, "rounded_per_line": true, "coupon": null}
```

## What is not done? {#open fold}

@callout level=warning title="Not measured"
| The invoice comparison (R2) was not run: the invoice service is not reachable from this machine. |
