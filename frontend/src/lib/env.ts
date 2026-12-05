import { z } from "zod";

const envSchema = z.object({
  NEXT_PUBLIC_APP_NAME: z.string().trim().min(1).default("FinPilot"),
  NEXT_PUBLIC_APP_ENV: z
    .enum(["development", "staging", "production", "test"])
    .default("development"),
  NEXT_PUBLIC_API_BASE_URL: z
    .string()
    .trim()
    .url("NEXT_PUBLIC_API_BASE_URL must be a valid URL")
    .transform((url) => url.replace(/\/+$/, ""))
    .default("http://localhost:8000"),
  NEXT_PUBLIC_API_V1_PREFIX: z
    .string()
    .trim()
    .refine((prefix) => prefix.startsWith("/"), {
      message: "NEXT_PUBLIC_API_V1_PREFIX must start with '/'",
    })
    .transform((prefix) => prefix.replace(/\/+$/, "") || "/api/v1")
    .default("/api/v1"),
});

export type ClientEnv = z.infer<typeof envSchema>;

function parseClientEnv(): ClientEnv {
  const parsed = envSchema.safeParse({
    NEXT_PUBLIC_APP_NAME: process.env.NEXT_PUBLIC_APP_NAME,
    NEXT_PUBLIC_APP_ENV: process.env.NEXT_PUBLIC_APP_ENV,
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_API_V1_PREFIX: process.env.NEXT_PUBLIC_API_V1_PREFIX,
  });

  if (!parsed.success) {
    const formatted = parsed.error.issues
      .map((issue) => `${issue.path.join(".")}: ${issue.message}`)
      .join("; ");
    throw new Error(`Invalid frontend environment configuration: ${formatted}`);
  }

  return parsed.data;
}

export const env: ClientEnv = parseClientEnv();
