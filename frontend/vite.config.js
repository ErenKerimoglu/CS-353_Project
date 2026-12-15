import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api is forwarded to Flask, so the session cookie works without CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:5000" },
  },
});
