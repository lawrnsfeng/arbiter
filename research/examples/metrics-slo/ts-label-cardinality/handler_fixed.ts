import client from "prom-client";

export const registry = new client.Registry();
const requests = new client.Counter({
  name: "api_http_requests_total",
  help: "HTTP requests served.",
  labelNames: ["method", "path", "code"],
  registers: [registry],
});

export function handle(method: string, url: string): number {
  const code = url.startsWith("/users/") ? 200 : 404;
  const path = code === 200 ? "/users/:id" : "unmatched"; // route template, never the raw URL
  requests.inc({ method, path, code: String(code) });
  return code;
}
