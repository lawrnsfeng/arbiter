# @overview: notation coverage

Every notation element of UML 2.5.1 interaction overview diagrams (§17.10.1, Table 17.5, Fig. 17.27) and every
situation UML Distilled ch. 16 shows, with the corpus case that draws it. Case numbers are the file prefixes in this
folder. Covered: 18. Out of scope: 4.

| Notation | UML 2.5.1 | Shown in |
|---|---|---|
| Interaction frame `sd Name` around the whole diagram | §17.10.1, §17.2.4 | 01, 02, 03 |
| Heading lists the covered lifelines, `lifelines :A, :B` | §17.10.1 | 01, 02, 03 |
| Interaction use, a `ref` frame naming another interaction | §17.7.4 | 01, 02 |
| Interaction use with arguments and a return value, `session = Open(user)` | §17.7.4 | 03 |
| Inline interaction, an `sd` frame | §17.10.1, Table 17.5 | 01, 02, 03 |
| Inline interaction content: lifeline heads, dashed lifelines, messages in order | §17.3.4, §17.4.4 | 01, 03 |
| Synchronous call (filled head), asynchronous message (open head), reply (dashed) | §17.4.4 | 01, 03 |
| Initial node | §15.3.4 | 01, 02, 03 |
| Activity final node | §15.3.4 | 01, 02, 03 |
| Flow final node | §15.3.4 | 03 |
| Decision with guarded branches (alternative fragment) | §17.10.1 | 01, 02, 03 |
| Merge (end of an alternative) | §17.10.1 | 01, 02 |
| Fork and join (parallel fragment) | §17.10.1 | 02 |
| Join specification | §15.3.4 | 02 |
| Loop as a simple cycle through a merge | §17.10.1 | 02 |
| Duration constraint on a flow, `{0..5 min}` | §8.4, Fig. 17.27 | 01 |
| Note anchored to a node | §7.2.4 | 02 |
| Flow left to right (flow=right) | (layout) | 03 |

## Out of scope

| Notation | Why |
|---|---|
| Combined fragments, activation bars, self messages and gates inside an inline `sd` frame | An inline interaction draws lifelines and plain messages only; a richer one goes in its own `@sequence` and the overview names it with a `ref` node. |
| Inline communication or timing diagrams as nodes | Table 17.5 allows any interaction diagram inline; draw them as their own diagrams and use `ref` here. |
| Checking that branches nest properly (§17.10.1) | The layout draws any flow; the rule is left to the author. |
| "Exploding" an interaction use into the inline replica of its interaction | A tool view, not notation; write the inline `sd` node instead. |
