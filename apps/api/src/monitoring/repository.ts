import type { BiomarkerName } from '@health-agent/shared';
import type { Pool } from 'pg';

import type { Queryable } from '../db';
import type { StoredBiomarkerRecord } from '../types/domain';
import type { MonitoringKind, MonitoringRepositoryAlertInput, Severity } from './rules/types';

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

const toStoredBiomarkerRecord = (row: BiomarkerRow): StoredBiomarkerRecord => {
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

export interface MonitoringRepository {
  getBiomarkersGroupedByName(
    userId: string,
    db?: Queryable
  ): Promise<Map<BiomarkerName, StoredBiomarkerRecord[]>>;
  getLatestTwoBiomarkers(
    userId: string,
    biomarkerName: BiomarkerName,
    db?: Queryable
  ): Promise<StoredBiomarkerRecord[]>;
  findDuplicateOpenAlert(
    userId: string,
    biomarkerName: BiomarkerName,
    kind: MonitoringKind,
    severity: Severity,
    message: string,
    db?: Queryable
  ): Promise<boolean>;
  insertAlert(input: MonitoringRepositoryAlertInput, db?: Queryable): Promise<void>;
}

export class PgMonitoringRepository implements MonitoringRepository {
  public constructor(private readonly pool: Pool) {}

  public async getBiomarkersGroupedByName(
    userId: string,
    db: Queryable = this.pool
  ): Promise<Map<BiomarkerName, StoredBiomarkerRecord[]>> {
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
        WHERE user_id = $1
        ORDER BY biomarker_name, observed_at DESC, created_at DESC, id DESC
      `,
      [userId]
    );

    const grouped = new Map<BiomarkerName, StoredBiomarkerRecord[]>();

    for (const row of result.rows) {
      const record = toStoredBiomarkerRecord(row);
      const existing = grouped.get(record.name);

      if (!existing) {
        grouped.set(record.name, [record]);
        continue;
      }

      if (existing.length < 2) {
        existing.push(record);
      }
    }

    return grouped;
  }

  public async getLatestTwoBiomarkers(
    userId: string,
    biomarkerName: BiomarkerName,
    db: Queryable = this.pool
  ): Promise<StoredBiomarkerRecord[]> {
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
        WHERE user_id = $1
          AND biomarker_name = $2
        ORDER BY observed_at DESC, created_at DESC, id DESC
        LIMIT 2
      `,
      [userId, biomarkerName]
    );

    return result.rows.map(toStoredBiomarkerRecord);
  }

  public async findDuplicateOpenAlert(
    userId: string,
    biomarkerName: BiomarkerName,
    kind: MonitoringKind,
    severity: Severity,
    message: string,
    db: Queryable = this.pool
  ): Promise<boolean> {
    const result = await db.query(
      `
        SELECT 1
        FROM alerts
        WHERE user_id = $1
          AND biomarker_name = $2
          AND kind = $3
          AND severity = $4
          AND message = $5
          AND status = 'open'
        LIMIT 1
      `,
      [userId, biomarkerName, kind, severity, message]
    );

    return (result.rowCount ?? 0) > 0;
  }

  public async insertAlert(
    input: MonitoringRepositoryAlertInput,
    db: Queryable = this.pool
  ): Promise<void> {
    await db.query(
      `
        INSERT INTO alerts (
          user_id,
          biomarker_name,
          kind,
          severity,
          title,
          message,
          status,
          created_at,
          updated_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, 'open', NOW(), NOW())
      `,
      [input.userId, input.biomarkerName, input.kind, input.severity, input.title, input.message]
    );
  }
}
