import type { BiomarkerName, NormalizedBiomarker } from '@health-agent/shared';
import type { Pool } from 'pg';

import type { Queryable } from '../db';
import type { StoredBiomarkerRecord } from '../types/domain';

interface BiomarkerRow {
  id: string;
  user_id: string;
  report_id: string;
  biomarker_name: BiomarkerName;
  value: number;
  unit: string;
  observed_at: Date;
  reference_low: number | null;
  reference_high: number | null;
  created_at: Date;
}

const toDate = (value: Date | string): Date => {
  return value instanceof Date ? value : new Date(value);
};

const rowToStoredRecord = (row: BiomarkerRow): StoredBiomarkerRecord => {
  return {
    id: row.id,
    userId: row.user_id,
    reportId: row.report_id,
    name: row.biomarker_name,
    value: row.value,
    unit: row.unit,
    observedAt: toDate(row.observed_at),
    referenceLow: row.reference_low,
    referenceHigh: row.reference_high,
    createdAt: toDate(row.created_at)
  };
};

export interface InsertManyBiomarkersInput {
  userId: string;
  reportId: string;
  biomarkers: NormalizedBiomarker[];
}

export class BiomarkerRepository {
  public constructor(private readonly pool: Pool) {}

  public async insertMany(
    input: InsertManyBiomarkersInput,
    db: Queryable = this.pool
  ): Promise<void> {
    for (const biomarker of input.biomarkers) {
      await db.query(
        `
          INSERT INTO biomarker_records (
            user_id,
            report_id,
            biomarker_name,
            value,
            unit,
            observed_at,
            reference_low,
            reference_high,
            created_at
          )
          VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW())
        `,
        [
          input.userId,
          input.reportId,
          biomarker.name,
          biomarker.value,
          biomarker.unit,
          biomarker.observedAt,
          biomarker.referenceLow ?? null,
          biomarker.referenceHigh ?? null
        ]
      );
    }
  }

  public async listByUser(
    userId: string,
    name?: BiomarkerName,
    db: Queryable = this.pool
  ): Promise<StoredBiomarkerRecord[]> {
    const values: unknown[] = [userId];
    let whereClause = 'WHERE user_id = $1';

    if (name) {
      values.push(name);
      whereClause += ' AND biomarker_name = $2';
    }

    const result = await db.query<BiomarkerRow>(
      `
        SELECT
          id,
          user_id,
          report_id,
          biomarker_name,
          value,
          unit,
          observed_at,
          reference_low,
          reference_high,
          created_at
        FROM biomarker_records
        ${whereClause}
        ORDER BY observed_at DESC, created_at DESC
      `,
      values
    );

    return result.rows.map(rowToStoredRecord);
  }

  public async listLatestTwoByBiomarker(
    userId: string,
    db: Queryable = this.pool
  ): Promise<Map<BiomarkerName, StoredBiomarkerRecord[]>> {
    const result = await db.query<BiomarkerRow>(
      `
        WITH ranked AS (
          SELECT
            id,
            user_id,
            report_id,
            biomarker_name,
            value,
            unit,
            observed_at,
            reference_low,
            reference_high,
            created_at,
            ROW_NUMBER() OVER (
              PARTITION BY biomarker_name
              ORDER BY observed_at DESC, created_at DESC
            ) AS row_num
          FROM biomarker_records
          WHERE user_id = $1
        )
        SELECT
          id,
          user_id,
          report_id,
          biomarker_name,
          value,
          unit,
          observed_at,
          reference_low,
          reference_high,
          created_at
        FROM ranked
        WHERE row_num <= 2
        ORDER BY biomarker_name, observed_at DESC, created_at DESC
      `,
      [userId]
    );

    const byName = new Map<BiomarkerName, StoredBiomarkerRecord[]>();

    for (const row of result.rows) {
      const record = rowToStoredRecord(row);
      const existing = byName.get(record.name) ?? [];
      existing.push(record);
      byName.set(record.name, existing);
    }

    return byName;
  }
}
