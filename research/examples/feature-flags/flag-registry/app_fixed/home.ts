import { OpenFeature } from "@openfeature/server-sdk";

export async function showRecommendations(): Promise<boolean> {
  const off = await OpenFeature.getClient().getBooleanValue("recs-kill-switch", false);
  return !off;
}
