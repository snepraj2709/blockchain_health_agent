import { z } from 'zod';

const EnvSchema = z.object({
  API_PORT: z.coerce.number().int().min(1).max(65535).default(4000),
  API_MAX_UPLOAD_MB: z.coerce.number().positive().default(10),
  DATABASE_URL: z.string().url(),
  EXTRACTOR_BASE_URL: z.string().url(),
  EXTRACTOR_TIMEOUT_MS: z.coerce.number().int().positive().default(5000),
  ALERT_TREND_PCT_THRESHOLD: z.coerce.number().positive().default(20),
  LOG_LEVEL: z.enum(['fatal', 'error', 'warn', 'info', 'debug', 'trace', 'silent']).default('info')
});

export type EnvConfig = z.infer<typeof EnvSchema>;

export const loadEnv = (source: NodeJS.ProcessEnv = process.env): EnvConfig => {
  const parsed = EnvSchema.safeParse(source);

  if (!parsed.success) {
    throw new Error(`Invalid environment configuration: ${parsed.error.message}`);
  }

  return parsed.data;
};
