import { OpenFeature } from "@openfeature/server-sdk";

export const FLAG = "new-payment-path"; // release flag for a risky new payment path

/** Contract: the legacy path runs unless the flag service says "on". */
export async function paymentPath(): Promise<"legacy" | "new"> {
  const client = OpenFeature.getClient();
  return (await client.getBooleanValue(FLAG, false)) ? "new" : "legacy";
}
