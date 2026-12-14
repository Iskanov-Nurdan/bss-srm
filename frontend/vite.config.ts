/// <reference types="vitest/config" />
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const apiTarget = process.env.VITE_PROXY_TARGET ?? "http://localhost:8000";
const wsTarget = process.env.VITE_WS_PROXY_TARGET ?? "ws://localhost:8001";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true, xfwd: true },
      "/ws": { target: wsTarget, ws: true, changeOrigin: true },
    },
  },
  build: { chunkSizeWarningLimit: 1200 },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // > asyncUtilTimeout (5 с, src/test/setup.ts): ожидание findBy* не должно упираться в таймаут теста под нагрузкой
    testTimeout: 20000,
  },
});
