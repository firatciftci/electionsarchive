import { defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "electionsarchive-data",
    compatibilityDate: "2026-12-28",
    domains: ["data.electionsarchive.com"],
    assets: { notFoundHandling: "none", htmlHandling: "none" },
  },
});
