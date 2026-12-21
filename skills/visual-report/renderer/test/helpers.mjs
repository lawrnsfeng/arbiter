import { parse } from '../src/parse.mjs';
import { validate } from '../src/validate.mjs';
import { loadDesign } from '../src/tokens.mjs';

export const design = loadDesign();

export function check(text, ctx = {}) {
  const { doc, diagnostics } = parse(text, 't.vr.md');
  const all = [...diagnostics, ...validate(doc, design, { file: 't.vr.md', ...ctx })];
  return { doc, errors: all.filter((d) => d.severity === 'error'), warnings: all.filter((d) => d.severity === 'warning') };
}

export const MINIMAL = {
  implementation: `@meta kind=implementation repo=acme/shop base=main head=feature

# Cart totals round per line

Cart totals now round each line before summing. Tests pass.

@status state=done

## What changed? {#changes}

@changes
| src/cart.js | Rounds per line. |

## How was it checked? {#verification}

@facts
| Command | \`npm test\` |

@trace
| R1 | Round per line | met | \`cart.js:5\` | \`cart.test.js\` |
`,
  pr: `@meta kind=pr repo=acme/shop base=main head=feature

# Cart rounding per line

This PR moves rounding from the total to each line.

## What moved? {#changes}

@changes
| src/cart.js | Rounds per line. |

## How does a total flow now? {#how}

@graph id=flow title="Total flow"
| cart | Cart | module | | modified |
| total | Total |
| cart > total | sums lines |

@steps id=tour diagram=flow
| Lines round | Each line rounds first. | cart |
| Total sums | The total sums rounded lines. | total |
`,
  research: `@meta kind=research

# Crossings matter most

Edge crossings hurt diagram reading more than any other aesthetic [](source:p97).

@source id=p97 title="Purchase 1997" url=https://link.springer.com/chapter/10.1007/3-540-63938-1_67 strength=primary checked="abstract"

## What does the evidence say? {#claims}

@claims
| Crossings dominate. | p97 | primary |

@options noreply="We keep ELK."
| Keep ELK | No change | yes |
`,
  explainer: `@meta kind=explainer

# How a review runs

A review runs finders, then a verifier, then writes the report.

## What are the parts? {#map}

@graph id=parts title="Parts"
| cli | CLI |
| pipe | Pipeline |
| cli > pipe | starts |

@steps id=tour diagram=parts
| Start | The CLI starts the pipeline. | cli |
`,
  status: `@meta kind=status updated=2026-12-11T09:40+07:00

# Benchmark is running

12 of 20 PRs are reviewed. No errors so far.

@status state=running

@stages
| Fetch | done | 20 PRs | 4 min |
| Review | running | 12 of 20 | 2 h |

@needs
| check | Free disk before 18:00 | 5 GB left |
`,
  plan: `@meta kind=plan

# Backup retention plan waits on one answer

The plan keeps the newest backups per user. One retention question is open.

@status state=partial

@needs
| decide | Keep one backup or seven? | Changes storage cost |
`,
};
