// @states: UML 2.5.1 state machine diagrams (ch. 14 StateMachines; Fowler, UML Distilled ch. 10).
import { ID } from './common.mjs';
import { KINDS, rowShape, build, check, ids, twin } from './state-model.mjs';
import { render } from './state-render.mjs';

const directive = {
  name: 'states',
  describe:
    'A UML 2.5.1 state machine diagram. Element rows are `<kind> <id>` with a label and the id of the state or region they sit in: state (a rounded box; it becomes a composite when other rows sit in it, a submachine state with the submachine icon when its label reads `name : Machine`), region (an orthogonal region of a composite, split by dashed lines; each region has its own initial pseudostate), initial, final, terminate, choice, junction, history (H), deep-history (H*), fork, join, entry-point and exit-point (circles on the border of the state named in the third cell, or on the stm frame when machine= is set). A row `| <state> | <behaviour> |` adds a line to a state\'s internal compartment: `entry / action`, `exit / action`, `do / activity`, an internal transition `event [guard] / effect`, or a deferred event `event / defer`. A row `| a --> b | label |` is a transition: `trigger(params), trigger2 [guard] / effect`, `after(5 s)`, `when(x > 0)`; no label leaving a state is a completion transition, and a --> a is a self transition. Choice branches carry [guards] and at most one [else]. `| note <id> | text | <element> |` attaches a note. machine= draws the `stm` frame; protocol=yes marks it {protocol} and transitions read `[pre] event / [post]`.',
  args: { id: { required: true, ...ID }, title: { required: true }, direction: { values: ['right', 'down'] }, machine: {}, protocol: { values: ['yes'] } },
  rows: [
    { shape: 'transition', match: 'first cell contains " --> "', cells: [{ name: 'a --> b' }, { name: 'label', optional: true }] },
    { shape: 'note', match: 'first cell starts with "note "', cells: [{ name: 'note <id>' }, { name: 'text' }, { name: 'on', optional: true }] },
    { shape: 'element', match: `first cell is "<kind> <id>", kind one of ${KINDS.join(', ')}`, cells: [{ name: '<kind> <id>' }, { name: 'label', optional: true }, { name: 'in', optional: true }] },
    { shape: 'behavior', match: 'first cell is a state id alone', cells: [{ name: 'state' }, { name: 'behaviour' }] },
  ],
  example:
    '@states id=order-life title="Order lifecycle" direction=right\n| initial start |\n| state placed | Placed |\n| placed | entry / reserve stock |\n| state active | Active |\n| region pay | payment | active |\n| initial pi | | pay |\n| state unpaid | Unpaid | pay |\n| state paid | Paid | pay |\n| region ship | shipping | active |\n| initial si | | ship |\n| state packing | Packing | ship |\n| packing | do / pick items |\n| state sent | Sent | ship |\n| deep-history h | | pay |\n| state held | On hold |\n| held | cancel / defer |\n| final done |\n| start --> placed |\n| placed --> active | confirm |\n| pi --> unpaid |\n| unpaid --> paid | pay(amount) [amount ≥ total] |\n| si --> packing |\n| packing --> sent | after(2 h) / notify |\n| active --> held | hold |\n| held --> h | resume |\n| active --> done | deliver [paid] |\n| note n1 | Resuming returns to the exact substates left. | h |',
};

// transitions are rectilinear: the corpus test checks that no segment is slanted
export default { directive, rowShape, build, check, ids, render, twin, orthogonal: true };
