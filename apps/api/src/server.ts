import { buildApp } from './app';
import { loadEnv } from './config/env';
import { createPool } from './db';
import { buildMonitoringService } from './monitoring/monitoring.service';
import { PgMonitoringRepository } from './monitoring/repository';
import { AlertRepository } from './repositories/alertRepository';
import { BiomarkerRepository } from './repositories/biomarkerRepository';
import { ReportRepository } from './repositories/reportRepository';
import { UserRepository } from './repositories/userRepository';
import { ExtractorClient } from './services/extractorClient';
import { ReportIngestionService } from './services/reportIngestionService';

const start = async (): Promise<void> => {
  const env = loadEnv();
  const pool = createPool(env.DATABASE_URL);

  const userRepository = new UserRepository(pool);
  const reportRepository = new ReportRepository(pool);
  const biomarkerRepository = new BiomarkerRepository(pool);
  const alertRepository = new AlertRepository(pool);

  const extractorClient = new ExtractorClient(env.EXTRACTOR_BASE_URL, env.EXTRACTOR_TIMEOUT_MS);

  const reportIngestionService = new ReportIngestionService(
    pool,
    userRepository,
    reportRepository,
    biomarkerRepository,
    extractorClient
  );

  const monitoringRepository = new PgMonitoringRepository(pool);
  const monitorService = buildMonitoringService(
    monitoringRepository,
    env.ALERT_TREND_PCT_THRESHOLD
  );

  const app = buildApp(
    {
      userRepository,
      biomarkerRepository,
      alertRepository,
      reportIngestionService,
      monitorService
    },
    {
      level: env.LOG_LEVEL
    },
    {
      maxUploadMb: env.API_MAX_UPLOAD_MB
    }
  );

  app.addHook('onClose', async () => {
    await pool.end();
  });

  await app.listen({
    host: '0.0.0.0',
    port: env.API_PORT
  });
};

start().catch((error: unknown) => {
  console.error(error);
  process.exit(1);
});
