import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  reporter: "list",
  use: { baseURL: "http://localhost:8931", headless: true },
});
