import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Built into the Django app, which serves it at /widget/panel/ (inside the iframe).
export default defineConfig({
  plugins: [react()],
  base: "/widget/panel/",
  build: { outDir: "../backend/widget_dist/panel", emptyOutDir: true },
  server: { port: 5180 },
});
