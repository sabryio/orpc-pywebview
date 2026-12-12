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
// The transport is reusable: another app can build its own client with
// `createORPCClient(new PywebviewLink({...}))` and its own contract.
export { PywebviewLink } from "./link";
export type { LinkOptions } from "./link";
export {
  BridgeMethodError,
  BridgeNotReadyError,
  BridgeTimeoutError,
} from "./pywebview-core";

export const client: RouterContractClient<typeof contract> = createORPCClient(
  new PywebviewLink(),
);

/** TanStack Query utils derived from the oRPC client. */
export const orpc = createRouterUtils(client);
