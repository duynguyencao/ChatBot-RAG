import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Dev: proxy `/api` → FastAPI (mặc định 8080) để tránh CORS.
 * Production build: đặt `VITE_API_BASE` trỏ tới URL API thật.
 */
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "^/api": {
        target: process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8080",
        changeOrigin: true,
      },
      // Cùng backend — để FE gọi GET /health khi dev (không nằm dưới /api)
      "^/health": {
        target: process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8080",
        changeOrigin: true,
      },
    },
  },
});
