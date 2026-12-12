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
  BridgeAbortError,
  BridgeMethodError,
  BridgeNotReadyError,
  BridgeProtocolError,
  BridgeTimeoutError,
} from "./pywebview-core";

// The link options are written out with their documented defaults (see
// `DEFAULT_LINK_OPTIONS` in ./pywebview-core) so the wiring is visible here.
// Same behaviour as `new PywebviewLink()`: every value below is the default.
// The function-valued options (getApi, resolveMethod, subscribeState,
// onFrameGap) keep their built-in defaults.
export const client: RouterContractClient<typeof contract> = createORPCClient(
  new PywebviewLink({
    readyMethod: "sub_ready",
    cancelMethod: "sub_cancel",
    frameStateKey: "orpc_frame",
    subKey: "$orpc",
    subValue: "subscription",
    callTimeoutMs: 0,
    streamReadyTimeoutMs: 15_000,
    maxBufferedFrames: 1024,
    retry: { attempts: 2, delayMs: 100 },
  }),
);

/** TanStack Query utils derived from the oRPC client. */
export const orpc = createRouterUtils(client);
