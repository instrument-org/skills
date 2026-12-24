import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    name: "scripts",
    clearMocks: true,
    // How many of a file's concurrent tests run at once.
    maxConcurrency: 8,
  },
});
