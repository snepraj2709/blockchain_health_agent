import type { AlertKind, AlertSeverity, BiomarkerName } from '@health-agent/shared';
import type { Pool } from 'pg';

import type { Queryable } from '../db';
import type { StoredAlert } from '../types/domain';

interface AlertRow {
  id: string;
  user_id: string;
  biomarker_name: BiomarkerName;
  kind: AlertKind;
  severity: AlertSeverity;
  title: string;
  message: string;
  status: 'open' | 'resolved';
  created_at: Date;
  updated_at: Date;
}

const toDate = (value: Date | string): Date => {
  return value instanceof Date ? value : new Date(value);
};

const rowToStoredAlert = (row: AlertRow): StoredAlert => {
  return {
    id: row.id,
    userId: row.user_id,
    biomarkerName: row.biomarker_name,
    kind: row.kind,
    severity: row.severity,
    title: row.title,
    message: row.message,
    status: row.status,
    createdAt: toDate(row.created_at),
    updatedAt: toDate(row.updated_at)
  };
};

export interface CreateAlertInput {
  userId: string;
  biomarkerName: BiomarkerName;
  kind: AlertKind;
  severity: AlertSeverity;
  title: string;
  message: string;
}

export class AlertRepository {
  public constructor(private readonly pool: Pool) {}

  public async listOpenByUser(userId: string, db: Queryable = this.pool): Promise<StoredAlert[]> {
    const result = await db.query<AlertRow>(
      `
        SELECT
          id,
          user_id,
          biomarker_name,
          kind,
          severity,
          title,
          message,
          status,
          created_at,
          updated_at
        FROM alerts
        WHERE user_id = $1
          AND status = 'open'
        ORDER BY created_at DESC
      `,
      [userId]
    );

    return result.rows.map(rowToStoredAlert);
  }

  public async openAlertExists(
    userId: string,
    biomarkerName: BiomarkerName,
    kind: AlertKind,
    title: string,
    db: Queryable = this.pool
  ): Promise<boolean> {
    const result = await db.query(
      `
        SELECT 1
        FROM alerts
        WHERE user_id = $1
          AND biomarker_name = $2
          AND kind = $3
          AND title = $4
          AND status = 'open'
        LIMIT 1
      `,
      [userId, biomarkerName, kind, title]
    );

    return (result.rowCount ?? 0) > 0;
  }

  public async create(input: CreateAlertInput, db: Queryable = this.pool): Promise<void> {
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
