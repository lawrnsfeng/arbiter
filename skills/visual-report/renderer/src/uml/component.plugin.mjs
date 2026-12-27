// @components: component diagrams and composite structures in UML 2.5.1 notation (ch. 11 structured classifiers and
// collaborations; Fowler, UML Distilled ch. 13 and 14). Grammar, checks, layout and paint live in structure-core.mjs.
import { ID } from './common.mjs';
import { rowShape, build, check, render, twin, ids } from './structure-core.mjs';

const BOXES = ['component', 'subsystem', 'class', 'part', 'ref', 'interface', 'note', 'collaboration', 'use'];
const cfg = {
  type: 'components',
  tokens: ['--', '-->', '..>', '..|>', '--|>', '..', '-o', '-('],
  contains: { component: BOXES, subsystem: BOXES, class: BOXES, collaboration: ['role', 'note'] },
  needsParent: { part: ['component', 'subsystem', 'class'], ref: ['component', 'subsystem', 'class'], role: ['collaboration'] },
  portOwners: ['component', 'subsystem', 'class', 'part', 'ref'],
  interfaceOwners: ['component', 'subsystem', 'class', 'part', 'ref', 'port'],
  nouns: { component: 'Component', subsystem: 'Subsystem', class: 'Class', part: 'Part', ref: 'Reference part', interface: 'Interface', collaboration: 'Collaboration', role: 'Role', use: 'Collaboration use' },
};
const KINDS = [...BOXES, 'port', 'role'];

const box = (kind, what, last = { name: 'compartments', optional: true }) => ({
  shape: kind,
  match: `first cell starts with "${kind} "`,
  cells: [{ name: `${kind} <id>` }, { name: what }, { name: 'in', optional: true }, ...(last ? [last] : [])],
});

export default {
  directive: {
    name: 'components',
    describe:
      'A component diagram or composite structure in UML 2.5.1 notation (ch. 11). Element rows are `| <kind> <id> | name | in | … |`; `in` nests the element inside another, which then shows its white-box view. ' +
      'component and subsystem draw the box with the component icon; a label that starts with «keyword» (or <<keyword>>) replaces the default keyword. ' +
      'compartments are `;`-separated lines; a line that starts with «heading» (e.g. «provided interfaces» OrderEntry) or a bare `--` starts a new compartment: the black-box view. ' +
      'class is a structured classifier holding parts; part is `name : Type` with an optional multiplicity, ref a part not owned by composition (dashed). ' +
      'port sits on the boundary of its owner (side N, E, S or W; default: provided faces downstream, required upstream). ' +
      'interface with no operations, reached only by -o (provides: ball) and -( (requires: socket), is drawn as a lollipop; when one element provides it and another requires it, the socket cups the ball: an assembly connector. ' +
      'With operations, or as the target of ..|>, it is the «interface» box, and -o / -( become realization and «use» dependency. ' +
      'collaboration is a dashed ellipse holding roles; use is a collaboration use (`name : Collaboration`) whose `..` lines bind its roles (the label) to classes. ' +
      'Relations are `| a <token> b | label | tail | head |` (inside a table write the pipe of ..|> and --|> as \\|): -- connector (tail/head carry multiplicities or role names), --> delegation connector, ..> dependency (a one-word lowercase label becomes a «keyword»), ..|> realization, --|> generalization, .. dashed line (note anchor, role binding), -o provides, -( requires.',
    args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['down', 'right'], hint: 'down or right; default: whichever fits best' } },
    rows: [
      box('component', 'name'),
      box('subsystem', 'name'),
      box('class', 'name'),
      box('part', 'name : Type', { name: 'multiplicity', optional: true }),
      box('ref', 'name : Type', { name: 'multiplicity', optional: true }),
      { shape: 'port', match: 'first cell starts with "port "', cells: [{ name: 'port <id>' }, { name: 'name', optional: true }, { name: 'on' }, { name: 'side', optional: true, values: ['N', 'E', 'S', 'W'] }] },
      box('interface', 'name', { name: 'operations', optional: true }),
      box('collaboration', 'name', null),
      box('role', 'name : Type', { name: 'multiplicity', optional: true }),
      box('use', 'name : Collaboration', null),
      box('note', 'text', null),
      { shape: 'relation', match: 'first cell is "<id> <token> <id>", token one of -- --> ..> ..|> --|> .. -o -(', cells: [{ name: 'a <token> b' }, { name: 'label', optional: true }, { name: 'tail', optional: true }, { name: 'head', optional: true }] },
    ],
    example:
      '@components id=shop title="How the shop is wired"\n| component shop | Shop |\n| port web | http | shop | W |\n| component orders | Orders | shop |\n| component billing | Billing | shop |\n| interface pay | Payment | shop |\n| web --> orders | «delegate» |\n| billing -o pay |\n| orders -( pay |\n| component bank | «external» Bank Gateway | | «provided interfaces» Settlement |\n| billing ..> bank | use |',
  },
  // lines are rectilinear: the corpus test rejects slanted segments
  orthogonal: true,
  rowShape: rowShape(KINDS, cfg.tokens),
  build,
  check: (model, ctx) => check(model, ctx, cfg),
  ids,
  render: (model, design) => render(model, design, cfg),
  twin: (model) => twin(model, cfg),
};
