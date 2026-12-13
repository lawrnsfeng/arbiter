// Consumer contract test: records what the web front end needs from the users service.
import assert from "node:assert/strict";
import path from "node:path";
import { test } from "node:test";
import { MatchersV3, PactV4 } from "@pact-foundation/pact";
import { displayName } from "./client.ts";

const pact = new PactV4({
  consumer: "web",
  provider: "users",
  dir: path.resolve(import.meta.dirname, "pacts"),
});

test("display name comes from the user's name", async () => {
  await pact
    .addInteraction()
    .given("user 7 exists")
    .uponReceiving("a request for user 7 from the web front end")
    .withRequest("GET", "/users/7", (b) => b.headers({ Accept: "application/json" }))
    .willRespondWith(200, (b) => b.jsonBody({ id: MatchersV3.integer(7), name: MatchersV3.string("Ada") }))
    .executeTest(async (server) => {
      assert.equal(await displayName(server.url, 7), "ADA");
    });
});
