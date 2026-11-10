// fichier: frontend/vite.config.js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Le proxy /api est OPTIONNEL : avec CORS activé côté Backend V2, api.js appelle directement
// http://localhost:8000. Le proxy est une commodité de dev pour éviter toute question d'origine.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
