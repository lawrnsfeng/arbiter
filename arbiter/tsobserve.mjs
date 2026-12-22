// Node preload (`--import`) that records the observed runs of the state gate's TypeScript targets (T-56 TBD-2,
// T-61 P2): covplugin.py's observations for JavaScript. ARBITER_OBSERVE names the observe spec (statecheck.observe_spec);
// each process writes {"traces": {target: [[observation]]}} into ARBITER_OBSERVE_OUT/<pid>-<thread>.json at exit.
//
// A load hook appends one call to each target file so the class is wrapped where it is declared; every watched method
// then records the pre-state at its first call and the state after each return, labelled with the model action unless
// it threw. Observe expressions are read by a tiny interpreter (this.a.b, .length, === null), never eval.
// shortcut: hooks run in node's own loader (node --test, plain node); vitest and jest load modules through their own
// transformers and record nothing, so their targets stay "no traces" until a vitest/jest plugin exists.
import { readFileSync, writeFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { pathToFileURL } from "node:url";
import { threadId } from "node:worker_threads";

const SPEC = process.env.ARBITER_OBSERVE ? JSON.parse(readFileSync(process.env.ARBITER_OBSERVE, "utf8")) : [];
const OUT = process.env.ARBITER_OBSERVE_OUT;
const BY_URL = new Map();
for (const e of SPEC) {
  const url = pathToFileURL(e.file).href;
  if (!BY_URL.has(url)) BY_URL.set(url, []);
  BY_URL.get(url).push(e);
}
// The recorder's only state: append-only logs, never a lifecycle. Each observed object gets its own run per target
// (RUNS), opened at its first watched call while the target has fewer than caps[0] runs, else that object stays
// untraced; a run stops growing at caps[1] observations. Overlapping async calls on one object are not serialised:
// each settlement appends the state read when it settles, as covplugin does for coroutines.
const TRACES = {}; // target -> [run], a run is the list of one object's observations
const RUNS = new WeakMap(); // object -> {target: run}
const NAME = /^[A-Za-z_$][\w$]*$/;

function read(expr, self) {
  const isNull = expr.endsWith(" === null");
  let v = self;
  for (const part of expr.replace(/ === null$/, "").split(".").slice(1)) v = v == null ? undefined : v[part];
  if (isNull) return { v: v === null, len: false };
  return { v, len: expr.endsWith(".length") && typeof v === "number" };
}

function key(r, map) {
  let k = r.v === undefined ? "undefined" : JSON.stringify(r.v) ?? String(r.v);
  if (r.len && !(k in map)) {
    // an exact count, else the largest "N+" bucket below it (covplugin's len() rule)
    const plus = Object.keys(map)
      .filter((x) => /^\d+\+$/.test(x) && Number.parseInt(x) <= r.v)
      .map((x) => Number.parseInt(x));
    if (plus.length) k = `${Math.max(...plus)}+`;
  }
  return k in map ? map[k] : `__unmapped__ ${k}`;
}

function state(entry, self) {
  const out = {};
  for (const v of entry.vars) {
    try {
      out[v.name] = key(read(v.expr, self), v.map);
    } catch {
      out[v.name] = "__unmapped__ error"; // a failed read is recorded, never raised into the test
    }
  }
  return out;
}

function same(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

function run(entry, self) {
  let own = RUNS.get(self);
  if (!own) RUNS.set(self, (own = {}));
  if (!own[entry.target]) {
    const runs = (TRACES[entry.target] ??= []);
    if (runs.length >= entry.caps[0]) return null;
    runs.push((own[entry.target] = []));
  }
  return own[entry.target];
}

function wrap(cls, entry, method, action) {
  const orig = cls.prototype[method];
  if (typeof orig !== "function" || orig.__arbiterObserved) return;
  const wrapped = function (...args) {
    const obs = run(entry, this);
    if (obs && obs.length < entry.caps[1]) {
      const pre = state(entry, this);
      // the pre-state, and any change made since the last record by unwatched code, as its own unlabelled step
      if (!obs.length || !same(obs.at(-1).state, pre)) obs.push({ state: pre });
    }
    const done = (ok) => {
      if (obs && obs.length < entry.caps[1]) obs.push({ ...(ok && action ? { action } : {}), state: state(entry, this) });
    };
    let result;
    try {
      result = orig.apply(this, args);
    } catch (err) {
      done(false);
      throw err;
    }
    if (result && typeof result.then === "function") {
      return result.then(
        (x) => (done(true), x),
        (err) => {
          done(false);
          throw err;
        },
      );
    }
    done(true);
    return result;
  };
  wrapped.__arbiterObserved = true;
  cls.prototype[method] = wrapped;
}

globalThis.__arbiterObserve = (cls, url) => {
  if (typeof cls !== "function") return;
  for (const entry of BY_URL.get(url) ?? []) {
    for (const [q, action] of Object.entries(entry.calls)) {
      const [owner, method] = [q.slice(0, q.lastIndexOf(".")), q.slice(q.lastIndexOf(".") + 1)];
      if (owner === cls.name) wrap(cls, entry, method, action);
    }
  }
};

registerHooks({
  load(url, context, nextLoad) {
    const r = nextLoad(url, context);
    const entries = BY_URL.get(url);
    if (!entries || r.source == null) return r;
    const classes = new Set(
      entries.flatMap((e) => Object.keys(e.calls).map((q) => q.slice(0, q.lastIndexOf(".")))).filter((c) => NAME.test(c)),
    );
    const tail = [...classes]
      .map((c) => `globalThis.__arbiterObserve?.(typeof ${c} === "undefined" ? undefined : ${c}, ${JSON.stringify(url)});`)
      .join("\n");
    return { ...r, source: `${String(r.source)}\n;${tail}\n` };
  },
});

process.on("exit", () => {
  if (OUT && Object.keys(TRACES).length) {
    writeFileSync(`${OUT}/${process.pid}-${threadId}.json`, JSON.stringify({ traces: TRACES }));
  }
});
