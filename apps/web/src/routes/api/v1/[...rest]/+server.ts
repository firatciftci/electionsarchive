import { OpenAPIHandler } from "@orpc/openapi/fetch";
import { onError } from "@orpc/server";
import { report } from "#lib/server/rpc/report.js";
import { router } from "#lib/server/rpc/router.js";
import type { RequestHandler } from "./$types";

const handler = new OpenAPIHandler(router, { interceptors: [onError(report)] });

const handle: RequestHandler = async ({ request }) => {
  const { response } = await handler.handle(request, {
    prefix: "/api/v1",
    context: { headers: request.headers },
  });
  return response ?? new Response("Not found", { status: 404 });
};

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
