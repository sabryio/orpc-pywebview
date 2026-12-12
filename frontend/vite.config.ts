import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../dist",
    // dist/ lives outside the frontend root, so Vite will not empty it unless
    // asked; without this, every build leaves the previous hashed bundles behind.
    emptyOutDir: true,
  },
});
