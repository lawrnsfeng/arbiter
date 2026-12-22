import { snapshot, test } from "node:test";
import { basename, dirname, join } from "node:path";
import { formatReceipt } from "../src/receipt.ts";

snapshot.setResolveSnapshotPath((file) => join(dirname(file!), "__snapshots__", `${basename(file!)}.snap`));

test("formatReceipt", (t) => {
  t.assert.snapshot(
    formatReceipt(
      [
        { name: "coffee", qty: 2, unitCents: 250 },
        { name: "bagel", qty: 1, unitCents: 325 },
      ],
      "EUR",
    ),
  );
});
