// Discriminated union: each state carries only its own fields.
type Fetch =
  | { kind: "loading" }
  | { kind: "ok"; data: string }
  | { kind: "failed"; error: string }
  | { kind: "cancelled" }; // new state added after label() was written

// @ts-expect-error -- a state with data and error cannot be built
const impossible: Fetch = { kind: "loading", data: "rows", error: "timeout" };

function assertNever(x: never): never {
  throw new Error(`unhandled state ${JSON.stringify(x)}`);
}

export function label(f: Fetch): string {
  switch (f.kind) {
    case "loading":
      return "loading";
    case "ok":
      return `got ${f.data}`;
    case "failed":
      return `failed: ${f.error}`;
    default:
      return assertNever(f); // tsc names every place the new state is unhandled
  }
}

console.log(impossible);
