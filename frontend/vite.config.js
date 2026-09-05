import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Two modes:
//   npm run dev   -> dev server on :5173, proxies /api and /records to a
//                     Flask backend for fast iteration + hot reload. That
//                     backend defaults to 127.0.0.1:5000 (same machine),
//                     but can be pointed at another machine on the network
//                     by setting VITE_BACKEND_URL -- see .env.example.
//   npm run build -> outputs straight into ../app/dist, which router.py
//                     serves directly. This is what you want for sharing
//                     with someone else or a defense demo: everything is
//                     reachable from ONE url (http://<host-ip>:5000), and
//                     the app itself needs NO configuration to work across
//                     machines -- api.js uses relative fetch URLs, which
//                     automatically resolve against whatever host served
//                     the page. The only things that matter for LAN access
//                     in build mode are (1) Flask binding to 0.0.0.0
//                     instead of 127.0.0.1 (see app/router.py) and
//                     (2) the host machine's firewall allowing the port.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendTarget = env.VITE_BACKEND_URL || "http://127.0.0.1:5000";

  return {
    plugins: [react(), tailwindcss()],
    build: {
      outDir: "../app/dist",
      emptyOutDir: true,
    },
    server: {
      port: 5173,
      host: true, // listen on 0.0.0.0 too, so others can reach YOUR dev server
      proxy: {
        "/api": backendTarget,
        "/records": backendTarget,
      },
    },
  };
});
