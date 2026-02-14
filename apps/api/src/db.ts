import { Pool, type PoolClient } from 'pg';

export type Queryable = Pick<Pool, 'query'> | Pick<PoolClient, 'query'>;

export const createPool = (databaseUrl: string): Pool => {
  return new Pool({ connectionString: databaseUrl });
};

export const withTransaction = async <T>(
  pool: Pool,
  operation: (client: PoolClient) => Promise<T>
): Promise<T> => {
  const client = await pool.connect();

  try {
    await client.query('BEGIN');
    const result = await operation(client);
    await client.query('COMMIT');
    return result;
  } catch (error) {
    await client.query('ROLLBACK');
    throw error;
  } finally {
    client.release();
  }
};
