import { ORPCError } from "@orpc/server";

export function report(error: unknown) {
  if (!(error instanceof ORPCError) || error.code === "INTERNAL_SERVER_ERROR") {
    console.error("A request failed:", error);
  }
}
