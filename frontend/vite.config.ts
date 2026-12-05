import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the browser only talks to this server (port 3000).
// Requests to /api are forwarded to the FastAPI backend, so there are no CORS problems.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: "127.0.0.1",
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
});
