// @deployment: deployment diagrams in UML 2.5.1 notation (ch. 19 deployments; Fowler, UML Distilled ch. 8). Grammar,
// checks, layout and paint live in structure-core.mjs.
import { ID } from './common.mjs';
import { rowShape, build, check, render, twin, ids } from './structure-core.mjs';

const HOLDS = ['node', 'device', 'env', 'artifact', 'spec', 'component', 'note'];
const cfg = {
  type: 'deployment',
  tokens: ['--', '..>', '--|>', '..'],
  contains: { node: HOLDS, device: HOLDS, env: HOLDS, artifact: ['artifact', 'component', 'note'] },
  needsParent: {},
  headerProps: ['node', 'device', 'env'],
  portOwners: [],
  interfaceOwners: [],
  nouns: { node: 'Node', device: 'Device', env: 'Execution environment', artifact: 'Artifact', spec: 'Deployment specification', component: 'Component' },
  say: { '--': 'communicates with', '--|>': 'is a kind of' },
};

const row = (kind, what, last) => ({
  shape: kind,
  match: `first cell starts with "${kind} "`,
  cells: [{ name: `${kind} <id>` }, { name: what }, { name: 'in', optional: true }, ...(last ? [{ name: last, optional: true }] : [])],
});

export default {
  directive: {
    name: 'deployment',
    describe:
      'A deployment diagram in UML 2.5.1 notation (ch. 19). Element rows are `| <kind> <id> | name | in | … |`; `in` nests the element inside a node, which is how an artifact is deployed on it. ' +
      'node, device («device») and env («executionEnvironment») are 3-D boxes and nest freely; a name `name : Type` (or `: Type`) is an instance and is underlined. ' +
      'A label that starts with «keyword» (or <<keyword>>) replaces the default keyword, e.g. «container» for an execution environment. ' +
      'properties are `;`-separated lines; `{tag = value}` lines are tagged values in mono, «heading» or `--` starts a new compartment. ' +
      'artifact draws the box with the document icon, spec a «deployment spec» with its properties, component a component box (the target of «manifest»). ' +
      'Relations are `| a <token> b | label | tail | head |`: -- communication path (label: the protocol; tail/head: multiplicities), ..> dependency (deploy and manifest become «deploy», «manifest»), --|> generalization, .. dashed line (note anchor).',
    args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['down', 'right'], hint: 'down or right; default: whichever fits best' } },
    rows: [
      row('node', 'name', 'properties'),
      row('device', 'name', 'properties'),
      row('env', 'name', 'properties'),
      row('artifact', 'name', 'compartments'),
      row('spec', 'name', 'properties'),
      row('component', 'name', 'compartments'),
      row('note', 'text'),
      { shape: 'relation', match: 'first cell is "<id> <token> <id>", token one of -- ..> --|> ..', cells: [{ name: 'a <token> b' }, { name: 'label', optional: true }, { name: 'tail', optional: true }, { name: 'head', optional: true }] },
    ],
    example:
      '@deployment id=shop-deploy title="Where the shop runs"\n| device phone | : Phone | | {os = Android} |\n| node web | web01 : Server |\n| env tomcat | «container» Tomcat 10 | web |\n| artifact war | shop.war | tomcat |\n| component orders | Orders |\n| node db | db01 : Server |\n| env pg | PostgreSQL 16 | db |\n| war ..> orders | manifest |\n| phone -- web | HTTPS | * | 1 |\n| web -- db | JDBC | 1..* | 1 |',
  },
  // lines are rectilinear: the corpus test rejects slanted segments
  orthogonal: true,
  rowShape: rowShape(['node', 'device', 'env', 'artifact', 'spec', 'component', 'note'], cfg.tokens),
  build,
  check: (model, ctx) => check(model, ctx, cfg),
  ids,
  render: (model, design) => render(model, design, cfg),
  twin: (model) => twin(model, cfg),
};
