import { createHash } from 'crypto';
import type { Pool } from 'pg';

import { withTransaction } from '../db';
import type { BiomarkerRepository } from '../repositories/biomarkerRepository';
import type { ReportRepository } from '../repositories/reportRepository';
import type { UserRepository } from '../repositories/userRepository';
import type { ExtractorClient } from './extractorClient';

export interface IngestReportInput {
  userId: string;
  fileName: string;
  mimeType: string;
  fileBuffer: Buffer;
}

export interface IngestReportResult {
  reportId: string;
  userId: string;
  fileName: string;
  ingestedCount: number;
  createdAt: string;
}

export class ReportIngestionService {
  public constructor(
    private readonly pool: Pool,
    private readonly userRepository: UserRepository,
    private readonly reportRepository: ReportRepository,
    private readonly biomarkerRepository: BiomarkerRepository,
    private readonly extractorClient: ExtractorClient
  ) {}

  public async ingest(input: IngestReportInput): Promise<IngestReportResult> {
    const sizeBytes = input.fileBuffer.byteLength;
    const sha256 = createHash('sha256').update(input.fileBuffer).digest('hex');

    return withTransaction(this.pool, async (db) => {
      await this.userRepository.upsert(input.userId, db);

      const report = await this.reportRepository.create(
        {
          userId: input.userId,
          fileName: input.fileName,
          mimeType: input.mimeType,
          sizeBytes,
          sha256
        },
        db
      );

      const biomarkers = await this.extractorClient.extract({
        fileBuffer: input.fileBuffer,
        fileName: input.fileName,
        mimeType: input.mimeType,
        userId: input.userId,
        reportId: report.id
      });

      await this.biomarkerRepository.insertMany(
        {
          userId: input.userId,
          reportId: report.id,
          biomarkers
        },
        db
      );

      return {
        reportId: report.id,
        userId: input.userId,
        fileName: input.fileName,
        ingestedCount: biomarkers.length,
        createdAt: report.createdAt.toISOString()
      };
    });
  }
}
