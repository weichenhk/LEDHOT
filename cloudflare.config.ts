import { defineConfig } from "cf/config";

// The directory is passed explicitly to cf deploy. No server-side code or bindings.
export default defineConfig({
  worker: {
    name: "ledhot-static",
    compatibilityDate: "2026-12-01",
    workersDev: true,
    previewUrls: false,
    assets: { htmlHandling: "auto-trailing-slash", notFoundHandling: "none" },
  },
});
