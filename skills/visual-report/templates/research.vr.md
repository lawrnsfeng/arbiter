@meta kind=research date=2026-12-11 sample=true

# Diagrams read best with no crossings and straight, orthogonal edges

Edge crossings are the layout property that hurts diagram reading most [](source:purchase). Curved edges read slower than straight ones [](source:survey). Our renderer should minimise crossings first, then bends.

- Crossings had the largest effect of the aesthetics tested.
- Symmetry and collinearity help people remember a diagram.
- Curves were liked for looks, not for speed or accuracy.

## What does the evidence say? {#claims}

@claims
| Edge crossings have the largest effect on understanding of the aesthetics tested. | purchase | primary |
| Symmetry, collinearity and orthogonality help people recall a diagram. | marriott | primary |
| Straight links beat curved ones on time and errors. | survey | secondary |
| A layered layout with orthogonal routing fits these rules best for our diagrams. | purchase,survey | inference |

## How do the engines compare? {#engines}

@compare columns="ELK,dagre,Graphviz"
| Crossings on our fixtures | {good:fewest} | {caution:more} | {caution:more} |
| Edge routing | orthogonal | polyline | spline or ortho |
| Licence | EPL-2.0 | MIT | Apache-2.0 (wasm) |
| Unpacked size | 8.2 MB | 1.4 MB | 2.2 MB |

ELK is the largest package, but ==it had the fewest crossings on every fixture==; it runs only at render time.

@bars id=size title="Unpacked npm size" unit=MB origin=measured
| elkjs | 8.2 | | render time only |
| dagre | 1.4 |
| wasm-graphviz | 2.2 |

## What should we do? {#decide}

@options noreply="I keep ELK as the default engine."
| Keep ELK | Fewest crossings; largest package, but it runs only at render time. | yes |
| Switch to dagre | Smaller; more crossings and diagonal edges. |

@callout level=note title="Scope"
| Purchase 1997 was read as an abstract only; the survey summarises the curved-edge studies. |

@source id=purchase title="Purchase 1997, Which aesthetic has the greatest effect on human understanding?" url=https://link.springer.com/chapter/10.1007/3-540-63938-1_67 strength=primary checked="abstract only"
@source id=marriott title="Marriott et al. 2012, Memorability of visual features in network diagrams" url=https://users.monash.edu/~mwybrow/papers/marriott-infovis-2012.pdf strength=primary checked="results section"
@source id=survey title="Graph drawing readability survey (University of Glasgow eprint)" url=https://eprints.gla.ac.uk/227646/1/227646.pdf strength=secondary checked="section on curved edges"
