// Seeded simulation of concurrent Seats.book() calls with fast-check's scheduler.
// The scheduler decides when each buyer arrives and when each pending charge settles; the seed fixes every choice.
// Usage: node sim.ts find <Seats|SeatsNoRollback|SeatsFixed> <seed> | node sim.ts replay <class> <seed> <path>
import fc from "fast-check";
import { Seats, SeatsFixed, SeatsNoRollback } from "./seats.ts";

const [mode, which, seedArg, pathArg] = process.argv.slice(2);
const Impl = { Seats, SeatsNoRollback, SeatsFixed }[which] ?? Seats;
const CAPACITY = 1;

const property = fc.asyncProperty(
  fc.scheduler(),
  fc.integer({ min: 2, max: 3 }), // buyers
  fc.array(fc.boolean(), { minLength: 3, maxLength: 3 }), // fault plan: is the i-th charge declined?
  async (s, buyers, declined) => {
    const charges = Array.from({ length: buyers }, (_, i) =>
      s.scheduleFunction(async () => {
        if (declined[i]) throw new Error("card declined");
      }),
    );
    let sold = 0;
    let next = 0;
    const seats = new Impl({ charge: () => charges[next++]() });
    const calls = Array.from({ length: buyers }, (_, i) =>
      // The arrival itself is a scheduled task, so buyers can arrive before or after another's charge settles.
      s
        .schedule(Promise.resolve(`buyer ${i} arrives`))
        .then(() => seats.book())
        .then(
          () => void sold++,
          () => {},
        ),
    );
    await s.waitFor(Promise.all(calls));
    // Contract: "a seat is never sold twice": seats left never negative, and seats left + seats sold = capacity.
    if (seats.left < 0 || seats.left + sold !== CAPACITY) {
      throw new Error(`seat contract broken: left=${seats.left} sold=${sold}`);
    }
  },
);

const seed = Number(seedArg);
const params =
  mode === "replay" ? { seed, path: pathArg, endOnFailure: true } : { seed, numRuns: 1000 };
const out = await fc.check(property, params);
console.log(`${Impl.name} ${mode} seed=${seed}${mode === "replay" ? ` path=${pathArg}` : ""}`);
console.log(`failed=${out.failed} runs=${out.numRuns} shrinks=${out.numShrinks}`);
if (out.failed) {
  console.log(`counterexamplePath=${out.counterexamplePath}`);
  console.log(`error=${(out.errorInstance as Error).message}`);
  console.log(`counterexample=${fc.stringify(out.counterexample)}`);
}
process.exitCode = out.failed ? 1 : 0;
