/**
 * Public RPC entry point.
 *
 *   import { orpc, orpcUtils } from "./rpc";
 *
 *   const result = await orpc.get_message();
 *
 *   const output = await orpc.analyze_text({ text: "hello world" });
 *
 *   orpcUtils.analyze_text.mutationOptions()  — TanStack Query option builders
 */

import { createORPCClient } from "@orpc/client";
import type { RouterContractClient } from "@orpc/contract";
import { createRouterUtils } from "@orpc/tanstack-query";

import { contract } from "./contract";
import { PywebviewLink } from "./link";

export { contract } from "./contract";

export const client: RouterContractClient<typeof contract> = createORPCClient(
  new PywebviewLink(),
);

/** TanStack Query utils derived from the oRPC client. */
export const orpc = createRouterUtils(client);
