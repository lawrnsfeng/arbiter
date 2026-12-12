// Upgrade-downgrade test in the shape AWS describes: deploy to half the fleet (old and new
// versions coexist), complete the deployment, then roll back, with traffic running in every
// stage. Every read must return the value that was written, whichever server wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { type Store, type Version, v1, v2, prepare, activate } from "./versions.ts";

function upgradeDowngrade(from: Version, to: Version): void {
  const store: Store = new Map();
  const expected = new Map<string, number>();
  const fleet: Version[] = [from, from, from, from];
  let n = 0;
  const traffic = (stage: string) => {
    for (let i = 0; i < 40; i++) {
      const server = fleet[i % fleet.length];
      const id = `order-${n % 25}`;
      const cents = 100 + ((n * 37) % 900);
      n++;
      server.write(store, id, cents);
      expected.set(id, cents);
      for (const [key, want] of expected) {
        const reader = fleet[(i + 1) % fleet.length];
        assert.equal(reader.read(store, key), want, `${stage}: ${reader.name} read ${key}`);
      }
    }
  };
  traffic(`all ${from.name}`);
  fleet[0] = fleet[1] = to;
  traffic(`half ${to.name}`);
  fleet.fill(to);
  traffic(`all ${to.name}`);
  fleet[0] = fleet[1] = from;
  traffic(`rolling back to ${from.name}`);
  fleet.fill(from);
  traffic(`all ${from.name} after rollback`);
}

const plans: Record<string, [Version, Version][]> = {
  "one-step": [[v1, v2]],
  "two-phase": [[v1, prepare], [prepare, activate]],
};
const plan = process.env.RELEASE ?? "two-phase";

for (const [from, to] of plans[plan]) {
  test(`${plan}: ${from.name} -> ${to.name} is safe to roll forward and back`, () => upgradeDowngrade(from, to));
}

if (plan === "two-phase") {
  test("two-phase: activate cannot roll back past prepare (AWS: you cannot roll back both changes)", () => {
    assert.throws(() => upgradeDowngrade(v1, activate), /cannot parse/);
  });
}
