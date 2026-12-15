import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  const authTarget = env.AUTH_SERVICE_URL || "http://localhost:8001";
  const catalogTarget = env.CATALOG_SERVICE_URL || "http://localhost:8002";
  const bookingTarget = env.BOOKING_SERVICE_URL || "http://localhost:8003";
  const notificationTarget = env.NOTIFICATION_SERVICE_URL || "http://localhost:8004";

  return {
    plugins: [react()],
    server: {
      port: 5173,
      host: "0.0.0.0",
      proxy: {
        "/api/auth": {
          target: authTarget,
          changeOrigin: true,
        },
        "/api/catalog": {
          target: catalogTarget,
          changeOrigin: true,
        },
        "/api/booking": {
          target: bookingTarget,
          changeOrigin: true,
        },
        "/api/notifications": {
          target: notificationTarget,
          changeOrigin: true,
        },
      },
    },
  };
});
