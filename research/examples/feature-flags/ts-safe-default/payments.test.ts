import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { InMemoryProvider, OpenFeature } from "@openfeature/server-sdk";

const mod = await import(process.env.PAYMENTS_MODULE ?? "./payments.ts");
const variants = { on: true, off: false };

async function provide(flags: Record<string, unknown>): Promise<void> {
  await OpenFeature.setProviderAndWait(new InMemoryProvider(flags as never));
}

afterEach(async () => { await OpenFeature.clearProviders(); });

test("flag off: legacy path", async () => {
  await provide({ [mod.FLAG]: { variants, defaultVariant: "off", disabled: false } });
  assert.equal(await mod.paymentPath(), "legacy");
});

test("flag on: new path", async () => {
  await provide({ [mod.FLAG]: { variants, defaultVariant: "on", disabled: false } });
  assert.equal(await mod.paymentPath(), "new");
});

test("flag missing (archived, renamed or not yet created): legacy path", async () => {
  await provide({});
  const d = await OpenFeature.getClient().getBooleanDetails(mod.FLAG, false);
  console.log(`details: errorCode=${d.errorCode} reason=${d.reason}`);
  assert.equal(await mod.paymentPath(), "legacy");
});

test("flag disabled in the flag service: legacy path", async () => {
  await provide({ [mod.FLAG]: { variants, defaultVariant: "on", disabled: true } });
  assert.equal(await mod.paymentPath(), "legacy");
});
