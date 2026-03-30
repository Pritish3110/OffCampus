import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/health": "http://localhost:8000",
      "/login": "http://localhost:8000",
      "/signup": "http://localhost:8000",
      "/me": "http://localhost:8000",
      "/profile": "http://localhost:8000",
      "/scrape": "http://localhost:8000",
      "/jobs": "http://localhost:8000",
      "/apply": "http://localhost:8000",
      "/status": "http://localhost:8000",
      "/analytics": "http://localhost:8000",
      "/logs": "http://localhost:8000",
      "/applications": "http://localhost:8000"
    }
  }
});

