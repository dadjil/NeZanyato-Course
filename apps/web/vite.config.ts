import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: "0.0.0.0",
    proxy: {
      "/api/auth": {
        target: "http://localhost:8001",
        changeOrigin: true,
      },
      "/api/catalog": {
        target: "http://localhost:8002",
        changeOrigin: true,
      },
      "/api/booking": {
        target: "http://localhost:8003",
        changeOrigin: true,
      },
      "/api/notifications": {
        target: "http://localhost:8004",
        changeOrigin: true,
      },
    },
  },
});
