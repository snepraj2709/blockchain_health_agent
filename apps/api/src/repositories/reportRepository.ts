import type { Pool } from 'pg';

import type { Queryable } from '../db';
import type { StoredReport } from '../types/domain';

interface ReportRow {
  id: string;
  user_id: string;
  file_name: string;
  created_at: Date;
}

export interface CreateReportInput {
  userId: string;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  sha256: string;
}

export class ReportRepository {
  public constructor(private readonly pool: Pool) {}

  public async create(input: CreateReportInput, db: Queryable = this.pool): Promise<StoredReport> {
    const result = await db.query<ReportRow>(
      `
        INSERT INTO reports (user_id, file_name, mime_type, size_bytes, sha256, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, NOW(), NOW())
        RETURNING id, user_id, file_name, created_at
      `,
      [input.userId, input.fileName, input.mimeType, input.sizeBytes, input.sha256]
    );

    const row = result.rows[0];

    if (!row) {
      throw new Error('Failed to create report record.');
    }

    return {
      id: row.id,
      userId: row.user_id,
      fileName: row.file_name,
      createdAt: row.created_at
    };
  }
}
