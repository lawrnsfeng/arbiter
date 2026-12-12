// Replays z3's model on the real TypeScript function and checks the @post contract.
import { pageBounds, pageBoundsFixed } from "./page.ts";

const [page, size, total] = process.argv.slice(2).map(Number);
for (const [name, fn] of [["pageBounds", pageBounds], ["pageBoundsFixed", pageBoundsFixed]] as const) {
  const [start, end] = fn(page, size, total);
  const ok = 0 <= start && start <= end && end <= total && end - start <= size;
  console.log(`${name}(${page}, ${size}, ${total}) = [${start}, ${end}] post ${ok ? "holds" : "BROKEN"}`);
}
