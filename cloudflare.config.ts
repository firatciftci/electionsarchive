import { defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "electionsarchive",
    compatibilityDate: "2026-12-28",
    domains: ["electionsarchive.com", "www.electionsarchive.com"],
    assets: {
      notFoundHandling: "single-page-application",
      htmlHandling: "drop-trailing-slash",
    },
  },
});
