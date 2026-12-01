// SPDX-License-Identifier: AGPL-3.0-or-later
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  // Loopback per default. Per provare da un altro dispositivo sulla stessa rete,
  // mettere in frontend/.env.local (non versionato):
  //   OPENCARE_DEV_HOST=192.168.0.109
  const env = loadEnv(mode, process.cwd(), "");
  const host = env.OPENCARE_DEV_HOST || process.env.OPENCARE_DEV_HOST || "127.0.0.1";

  return {
    plugins: [react()],
    server: {
      host,
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": {
          target: "http://127.0.0.1:8000",
          changeOrigin: false,
        },
      },
    },
    build: {
      outDir: "dist",
    },
  };
});
