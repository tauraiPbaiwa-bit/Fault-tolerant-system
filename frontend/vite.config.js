import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Proxies API calls straight through to the Flask router (port 5000) so
// the backend code needs zero changes -- it's the exact same endpoints
// dashboard.js used to call directly.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:5000",
      "/orders": "http://127.0.0.1:5000",
    },
  },
});
