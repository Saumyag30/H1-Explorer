import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Build output goes into the Python package so `pip install` ships the UI (spec 00 section 4).
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { outDir: "../src/h1explorer/web", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom", globals: true },
});
