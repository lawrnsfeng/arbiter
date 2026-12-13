// Parses a query string with nested keys into an object: "a[b]=1&c=2" -> { a: { b: "1" }, c: "2" }.
// Contract: the input is attacker-controlled (a URL); parsing must never change any object but the result.
type Tree = { [key: string]: string | Tree };

export function parseQuery(qs: string): Tree {
  const out: Tree = {};
  for (const pair of qs.split("&")) {
    const [rawKey, value = ""] = pair.split("=");
    const keys = rawKey.split(/[[\]]+/).filter(Boolean);
    if (keys.length === 0) continue;
    let node: Tree = out;
    for (const k of keys.slice(0, -1)) {
      const next = node[k];
      node = typeof next === "object" ? next : (node[k] = {});
    }
    node[keys[keys.length - 1]] = value;
  }
  return out;
}
