// Flags and optionals: the type admits states the program never means.
type Fetch = { loading: boolean; data?: string; error?: string };

const impossible: Fetch = { loading: true, data: "rows", error: "timeout" };

export function label(f: Fetch): string {
  if (f.loading) return "loading";
  if (f.error) return `failed: ${f.error}`;
  return `got ${f.data}`; // prints "got undefined" for {loading: false}
}

console.log(label(impossible), label({ loading: false }));
