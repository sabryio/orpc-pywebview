// API client — wraps pywebview calls with Zod validation.
// Every function validates the response shape before returning typed data.

import {
  fibonacciResponseSchema,
  messageResponseSchema,
  notificationResponseSchema,
  rustInfoSchema,
  statisticsResponseSchema,
  systemInfoSchema,
  textAnalysisResponseSchema,
} from "./schemas";

// pywebview injects this global; the bridge converts Python dicts to JS objects.
declare global {
  interface Window {
    pywebview?: {
      api: {
        get_message: () => Promise<unknown>;
        analyze_text: (text: string) => Promise<unknown>;
        calculate_fibonacci: (n: number) => Promise<unknown>;
        calculate_stats: (numbers: number[]) => Promise<unknown>;
        get_system_info: () => Promise<unknown>;
        get_rust_info: () => Promise<unknown>;
        show_notification: (message: string) => Promise<unknown>;
        close_app: () => Promise<void>;
      };
      state?: EventTarget;
      platform?: string;
      token?: string;
    };
  }
}

function getApi() {
  if (!window.pywebview?.api) {
    throw new Error("pywebview API not ready");
  }
  return window.pywebview.api;
}

export async function fetchMessage() {
  return messageResponseSchema.parse(await getApi().get_message());
}

export async function fetchSystemInfo() {
  return systemInfoSchema.parse(await getApi().get_system_info());
}

export async function fetchRustInfo() {
  return rustInfoSchema.parse(await getApi().get_rust_info());
}

export async function analyzeText(text: string) {
  return textAnalysisResponseSchema.parse(await getApi().analyze_text(text));
}

export async function calculateFibonacci(n: number) {
  return fibonacciResponseSchema.parse(await getApi().calculate_fibonacci(n));
}

export async function calculateStats(numbers: number[]) {
  return statisticsResponseSchema.parse(
    await getApi().calculate_stats(numbers),
  );
}

export async function sendNotification(message: string) {
  return notificationResponseSchema.parse(
    await getApi().show_notification(message),
  );
}

export async function closeApp() {
  await getApi().close_app();
}
