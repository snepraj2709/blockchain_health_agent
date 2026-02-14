import type { Pool } from 'pg';

import type { Queryable } from '../db';

export class UserRepository {
  public constructor(private readonly pool: Pool) {}

  public async exists(userId: string, db: Queryable = this.pool): Promise<boolean> {
    const result = await db.query('SELECT 1 FROM users WHERE id = $1 LIMIT 1', [userId]);
    return (result.rowCount ?? 0) > 0;
  }

  public async upsert(userId: string, db: Queryable = this.pool): Promise<void> {
    await db.query(
      `
        INSERT INTO users (id, created_at, updated_at)
        VALUES ($1, NOW(), NOW())
        ON CONFLICT (id)
        DO UPDATE SET updated_at = NOW()
      `,
      [userId]
    );
  }
}
