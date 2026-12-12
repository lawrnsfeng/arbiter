import { test } from "node:test";
import assert from "node:assert/strict";
import { handle, registry } from "./handler_buggy.ts";

// Prometheus instrumentation guide: keep a metric's cardinality below 10.
const MAX_SERIES = 10;

test("request counter stays bounded as distinct users grow", async () => {
  for (let id = 0; id < 1000; id++) handle("GET", `/users/${id}`);
  handle("GET", "/nope");
  const [metric] = await registry.getMetricsAsJSON();
  const series = metric.values.length;
  console.log(`api_http_requests_total series after 1000 users: ${series}`);
  assert.ok(series <= MAX_SERIES, `${series} series > ${MAX_SERIES}`);
});
