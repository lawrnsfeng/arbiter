@meta kind=pr repo=acme/shop base=main head=feature date=2026-12-11 sample=true

# Cart rounds per line; checkout gets a step list

This PR moves rounding from the cart total to each line and adds the checkout step list. It removes one dead module and renames the helpers.

- Storage is unchanged: no schema or file format moves.
- The cart's public totals change by at most one cent per line.

@needs
| check | Compare one invoice with its cart | Rounding moved from total to line | #flow |
| check | Search for imports of `src/util.js` | It is renamed to `src/helpers.js` | #changes |

## What moved? {#changes}

@changes
| src/cart.js | Rounds each line before summing. |
| src/checkout.js | New step list for checkout. |
| src/old.js | Removed; no imports found. |
| src/helpers.js | Renamed from `src/util.js`, content unchanged. |

## How does a total flow now? {#flow}

@graph id=total title="Cart total, before and after" direction=right
| group cart | Cart module |
| page | Cart page | ui |
| cart | cart.js | module | cart | modified | | yes |
| helpers | helpers.js | module | cart | modified |
| old | old.js | module | cart | removed |
| checkout | checkout.js | module | | added |
| invoice | Invoice service | external |
| page > cart | line items |
| cart > helpers | round() |
| cart > invoice | rounded lines | emphasis |
| page > checkout | steps | dashed |

@steps id=tour diagram=total
| Page sends line items | Unchanged: the page posts the same payload. | page |
| Each line rounds | New: `cart.js` rounds every line with `round()` from helpers. | cart |
| Helpers renamed | `util.js` is now `helpers.js`; same exports. | helpers |
| Invoice receives rounded lines | The invoice now sums the same numbers as the cart. | invoice |
| Checkout shows steps | New module; not yet wired into the page. | checkout |

@about diagram=total
| cart | note | Rounds each line before summing. |
| cart | ask | Does the total change? | By at most one cent per line, toward the invoice's numbers. |
| helpers | note | Renamed from `util.js`; same exports. |
| old | note | Deleted; no imports were left. |
| checkout | note | New step list, not yet wired into the page. |
| checkout | open | Which page should host the step list? |

## What does the rounding look like? {#code fold}

@diff path=src/cart.js lines=4:8
