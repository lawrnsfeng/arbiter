// Test-side recorder: wraps each model action in an OpenTelemetry span that carries the model's variables as
// attributes, then turns the finished spans into arbiter's observation format (covplugin's {"action"?, "state"}).
import { writeFileSync } from "node:fs";
import { SpanStatusCode } from "@opentelemetry/api";
import {
  BasicTracerProvider,
  InMemorySpanExporter,
  SimpleSpanProcessor,
} from "@opentelemetry/sdk-trace-base";

const exporter = new InMemorySpanExporter();
const provider = new BasicTracerProvider({ spanProcessors: [new SimpleSpanProcessor(exporter)] });
const tracer = provider.getTracer("arbiter-observe");
const ids = new WeakMap<object, number>();
let next = 0;

type Read = (self: any) => string;

export function observe(cls: { prototype: any; name: string }, actions: string[], vars: Record<string, Read>): void {
  const snap = (self: object, prefix: string) =>
    Object.fromEntries(Object.entries(vars).map(([k, read]) => [`${prefix}.${k}`, read(self)]));
  for (const name of actions) {
    const orig = cls.prototype[name];
    cls.prototype[name] = function (this: object, ...args: unknown[]) {
      if (!ids.has(this)) ids.set(this, ++next);
      const span = tracer.startSpan(`${cls.name}.${name}`, {
        attributes: { "arbiter.object": ids.get(this)!, "arbiter.action": name, ...snap(this, "state.before") },
      });
      try {
        return orig.apply(this, args);
      } catch (err) {
        span.recordException(err as Error);
        span.setStatus({ code: SpanStatusCode.ERROR, message: (err as Error).message });
        throw err;
      } finally {
        span.setAttributes(snap(this, "state.after"));
        span.end();
      }
    };
  }
}

export function dump(path: string, vars: string[]): void {
  const runs = new Map<number, object[]>();
  const state = (a: Record<string, unknown>, p: string) => Object.fromEntries(vars.map((v) => [v, String(a[`${p}.${v}`])]));
  for (const s of exporter.getFinishedSpans()) {
    const a = s.attributes as Record<string, unknown>;
    const id = a["arbiter.object"] as number;
    if (!runs.has(id)) runs.set(id, [{ state: state(a, "state.before") }]);
    // a call that threw is not a model action: record its state as an unlabelled step, as covplugin does
    const step = s.status.code === SpanStatusCode.ERROR ? {} : { action: a["arbiter.action"] };
    runs.get(id)!.push({ ...step, state: state(a, "state.after") });
  }
  writeFileSync(path, JSON.stringify([...runs.values()], null, 1));
  writeFileSync(path.replace(/\.json$/, ".spans.json"), JSON.stringify(exporter.getFinishedSpans().map((s) => ({
    name: s.name, status: s.status, attributes: s.attributes, events: s.events.map((e) => e.name),
  })), null, 1));
}
