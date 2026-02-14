import multipart, { type MultipartFile } from '@fastify/multipart';
import {
  GetAlertsResponseSchema,
  GetBiomarkersQuerySchema,
  GetBiomarkersResponseSchema,
  MonitorRunResponseSchema,
  UploadReportMultipartFieldsSchema,
  UploadReportResponseSchema,
  UserIdParamSchema
} from '@health-agent/shared';
import Fastify, {
  type FastifyInstance,
  type FastifyLoggerOptions,
  type FastifyRequest
} from 'fastify';

import { ExtractorUnavailableError } from './errors';
import type { AlertRepository } from './repositories/alertRepository';
import type { BiomarkerRepository } from './repositories/biomarkerRepository';
import type { UserRepository } from './repositories/userRepository';
import type { MonitoringService } from './monitoring/monitoring.service';
import type { ReportIngestionService } from './services/reportIngestionService';
import type { StoredAlert, StoredBiomarkerRecord } from './types/domain';

interface UploadPayload {
  userId: string;
  fileName: string;
  mimeType: string;
  fileBuffer: Buffer;
}

export interface AppDependencies {
  userRepository: Pick<UserRepository, 'exists'>;
  biomarkerRepository: Pick<BiomarkerRepository, 'listByUser'>;
  alertRepository: Pick<AlertRepository, 'listOpenByUser'>;
  reportIngestionService: Pick<ReportIngestionService, 'ingest'>;
  monitorService: Pick<MonitoringService, 'runForUser'>;
}

export interface AppOptions {
  maxUploadMb?: number;
}

const toBiomarkerResponse = (record: StoredBiomarkerRecord) => {
  return {
    id: record.id,
    userId: record.userId,
    reportId: record.reportId,
    name: record.name,
    value: record.value,
    unit: record.unit,
    observedAt: record.observedAt.toISOString(),
    referenceLow: record.referenceLow,
    referenceHigh: record.referenceHigh,
    createdAt: record.createdAt.toISOString()
  };
};

const toAlertResponse = (alert: StoredAlert) => {
  return {
    id: alert.id,
    userId: alert.userId,
    biomarkerName: alert.biomarkerName,
    kind: alert.kind,
    severity: alert.severity,
    message: alert.message,
    status: alert.status,
    createdAt: alert.createdAt.toISOString()
  };
};

const readFilePart = async (part: MultipartFile): Promise<Buffer> => {
  const chunks: Buffer[] = [];

  for await (const chunk of part.file as AsyncIterable<Buffer>) {
    chunks.push(chunk);
  }

  return Buffer.concat(chunks);
};

const parseUploadPayload = async (request: FastifyRequest): Promise<UploadPayload> => {
  let userId: string | undefined;
  let fileName: string | undefined;
  let mimeType: string | undefined;
  let fileBuffer: Buffer | undefined;

  for await (const part of request.parts()) {
    if (part.type === 'file') {
      if (part.fieldname !== 'file') {
        throw new Error('Unexpected file field. Use multipart field name "file".');
      }

      if (fileBuffer) {
        throw new Error('Only one file can be uploaded per request.');
      }

      fileBuffer = await readFilePart(part);
      fileName = part.filename || 'report.pdf';
      mimeType = part.mimetype;
      continue;
    }

    if (part.fieldname === 'userId') {
      userId = String(part.value);
    }
  }

  if (!fileBuffer || !fileName || !mimeType) {
    throw new Error('Missing required multipart file field "file".');
  }

  if (!userId) {
    throw new Error('Missing required multipart field "userId".');
  }

  return {
    userId,
    fileName,
    mimeType,
    fileBuffer
  };
};

export const buildApp = (
  dependencies: AppDependencies,
  logger: FastifyLoggerOptions | boolean = true,
  options: AppOptions = {}
): FastifyInstance => {
  const app = Fastify({ logger });
  const requestStartedAt = new WeakMap<FastifyRequest, number>();
  const maxUploadBytes = Math.floor((options.maxUploadMb ?? 10) * 1024 * 1024);

  app.addHook('onRequest', (request, _reply, done) => {
    requestStartedAt.set(request, Date.now());
    done();
  });

  app.addHook('onResponse', (request, reply, done) => {
    const startedAt = requestStartedAt.get(request) ?? Date.now();
    requestStartedAt.delete(request);

    request.log.info(
      {
        request_id: request.id,
        route: request.routeOptions.url,
        method: request.method,
        status: reply.statusCode,
        duration_ms: Date.now() - startedAt
      },
      'request completed'
    );

    done();
  });

  void app.register(multipart, {
    limits: {
      files: 1,
      fileSize: maxUploadBytes
    }
  });

  app.get('/health', () => {
    return { status: 'ok' };
  });

  app.post('/v1/reports/upload', async (request, reply) => {
    let payload: UploadPayload;

    try {
      payload = await parseUploadPayload(request);
    } catch (error) {
      return reply.status(400).send({
        message: error instanceof Error ? error.message : 'Invalid multipart payload.'
      });
    }

    const fields = UploadReportMultipartFieldsSchema.safeParse({ userId: payload.userId });

    if (!fields.success) {
      return reply.status(400).send({ message: fields.error.message });
    }

    if (payload.mimeType !== 'application/pdf') {
      return reply.status(400).send({ message: 'Only application/pdf uploads are supported.' });
    }

    try {
      const ingested = await dependencies.reportIngestionService.ingest({
        userId: fields.data.userId,
        fileName: payload.fileName,
        mimeType: payload.mimeType,
        fileBuffer: payload.fileBuffer
      });

      const response = UploadReportResponseSchema.parse(ingested);
      return reply.status(201).send(response);
    } catch (error) {
      if (error instanceof ExtractorUnavailableError) {
        return reply.status(502).send({ message: error.message });
      }

      request.log.error({ err: error }, 'Report ingestion failed.');
      return reply.status(500).send({ message: 'Failed to process report upload.' });
    }
  });

  app.get('/v1/users/:userId/biomarkers', async (request, reply) => {
    const params = UserIdParamSchema.safeParse(request.params);
    const query = GetBiomarkersQuerySchema.safeParse(request.query ?? {});

    if (!params.success) {
      return reply.status(400).send({
        message: params.error.message
      });
    }

    if (!query.success) {
      return reply.status(400).send({
        message: query.error.message
      });
    }

    const userExists = await dependencies.userRepository.exists(params.data.userId);

    if (!userExists) {
      return reply.status(404).send({ message: 'User not found.' });
    }

    const records = await dependencies.biomarkerRepository.listByUser(
      params.data.userId,
      query.data.name
    );

    const response = GetBiomarkersResponseSchema.parse({
      items: records.map(toBiomarkerResponse)
    });

    return reply.send(response);
  });

  app.get('/v1/users/:userId/alerts', async (request, reply) => {
    const params = UserIdParamSchema.safeParse(request.params);

    if (!params.success) {
      return reply.status(400).send({ message: params.error.message });
    }

    const userExists = await dependencies.userRepository.exists(params.data.userId);

    if (!userExists) {
      return reply.status(404).send({ message: 'User not found.' });
    }

    const alerts = await dependencies.alertRepository.listOpenByUser(params.data.userId);

    const response = GetAlertsResponseSchema.parse({
      items: alerts.map(toAlertResponse)
    });

    return reply.send(response);
  });

  app.post('/v1/users/:userId/monitor/run', async (request, reply) => {
    const params = UserIdParamSchema.safeParse(request.params);

    if (!params.success) {
      return reply.status(400).send({ message: params.error.message });
    }

    const userExists = await dependencies.userRepository.exists(params.data.userId);

    if (!userExists) {
      return reply.status(404).send({ message: 'User not found.' });
    }

    const startedAt = Date.now();
    request.log.info({ userId: params.data.userId }, 'monitoring started');

    const result = await dependencies.monitorService.runForUser(params.data.userId);
    const response = MonitorRunResponseSchema.parse(result);

    request.log.info(
      {
        userId: params.data.userId,
        evaluatedBiomarkers: response.evaluatedBiomarkers,
        alertsCreated: response.alertsCreated,
        alertsSkippedAsDuplicate: response.alertsSkippedAsDuplicate,
        duration_ms: Date.now() - startedAt
      },
      'monitoring completed'
    );

    return reply.send(response);
  });

  return app;
};
