import { z } from "zod";

// ---------------------------------------------------------------------------
// Response schemas — match Python Pydantic model_dump() output
// ---------------------------------------------------------------------------

export const messageResponseSchema = z.object({
  message: z.string(),
  timestamp: z.string(),
  backend: z.string(),
  count: z.number(),
  state: z.record(z.string(), z.unknown()).nullable().optional(),
});
export type MessageResponse = z.infer<typeof messageResponseSchema>;

export const textAnalysisSchema = z.object({
  characters: z.number(),
  words: z.number(),
  lines: z.number(),
  // Rust backend may include these; Python backend does not
  unique_words: z.number().optional(),
  avg_word_length: z.number().optional(),
});
export const textAnalysisResponseSchema = z.object({
  analysis: textAnalysisSchema,
  backend: z.string(),
});
export type TextAnalysisResponse = z.infer<typeof textAnalysisResponseSchema>;

export const fibonacciResponseSchema = z.object({
  result: z.number(),
  time_ms: z.number(),
  backend: z.string(),
});
export type FibonacciResponse = z.infer<typeof fibonacciResponseSchema>;

export const statisticsSchema = z.object({
  count: z.number(),
  mean: z.number(),
  stdev: z.number(),
  // Rust wrapper may include these; Python model does not
  sum: z.number().optional(),
  min: z.number().optional(),
  max: z.number().optional(),
});
export const statisticsResponseSchema = z.object({
  stats: statisticsSchema,
  backend: z.string(),
});
export type StatisticsResponse = z.infer<typeof statisticsResponseSchema>;

export const systemInfoSchema = z.object({
  os: z.string(),
  arch: z.string(),
  python_version: z.string().nullable().optional(),
});
export type SystemInfo = z.infer<typeof systemInfoSchema>;

export const versionInfoSchema = z.object({
  version: z.string(),
  rust_edition: z.string(),
  pyo3_version: z.string(),
  features: z.array(z.string()),
});

export const rustInfoSchema = z.object({
  available: z.boolean(),
  version: versionInfoSchema.nullable().optional(),
  error: z.string().nullable().optional(),
});
export type RustInfo = z.infer<typeof rustInfoSchema>;

export const notificationResponseSchema = z.object({
  success: z.boolean(),
});
export type NotificationResponse = z.infer<typeof notificationResponseSchema>;
