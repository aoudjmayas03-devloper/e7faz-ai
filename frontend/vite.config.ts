import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  // GitHub Pages serves this project from /e7faz-ai/.
  base: "/e7faz-ai/",
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173 },
});
