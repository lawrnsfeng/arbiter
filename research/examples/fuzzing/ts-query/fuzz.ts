import { parseQuery } from "./query";

// Jazzer.js fuzz target: any input string; the prototype-pollution bug detector is the oracle.
export function fuzz(data: Buffer): void {
  parseQuery(data.toString());
}
