import { GetBiomarkersResponseSchema } from '@health-agent/shared';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { type AppDependencies, buildApp } from '../app';
import type { StoredBiomarkerRecord } from '../types/domain';

const USER_ID = '4e8cb603-e9bb-4c2b-9710-f3eb2a57fbd1';
const REPORT_ID = '5b54f5ac-c887-43ce-bff6-c9b80516f0f1';
const RECORD_ID = '6f9a2f75-5e5f-4245-a674-b47091964d23';

const createDependencies = (overrides: Partial<AppDependencies> = {}): AppDependencies => {
  const defaultRecord: StoredBiomarkerRecord = {
    id: RECORD_ID,
    userId: USER_ID,
    reportId: REPORT_ID,
    name: 'HbA1c',
    value: 5.4,
    unit: '%',
    observedAt: new Date('2025-01-03T00:00:00.000Z'),
    referenceLow: 4,
    referenceHigh: 5.7,
    createdAt: new Date('2025-01-03T00:00:00.000Z')
  };

  return {
    userRepository: {
      exists: vi.fn().mockResolvedValue(true)
    },
    biomarkerRepository: {
      listByUser: vi.fn().mockResolvedValue([defaultRecord])
    },
    alertRepository: {
      listOpenByUser: vi.fn().mockResolvedValue([])
    },
    reportIngestionService: {
      ingest: vi.fn()
    },
    monitorService: {
      runForUser: vi.fn()
    },
    ...overrides
  };
};

describe('GET /v1/users/:userId/biomarkers', () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it('returns 404 when user does not exist', async () => {
    const dependencies = createDependencies({
      userRepository: {
        exists: vi.fn().mockResolvedValue(false)
      }
    });

    const app = buildApp(dependencies, false);

    try {
      const response = await app.inject({
        method: 'GET',
        url: `/v1/users/${USER_ID}/biomarkers`
      });

      expect(response.statusCode).toBe(404);
      expect(response.json()).toEqual({ message: 'User not found.' });
    } finally {
      await app.close();
    }
  });

  it('returns biomarker records that match the response schema', async () => {
    const listByUser = vi.fn().mockResolvedValue([
      {
        id: RECORD_ID,
        userId: USER_ID,
        reportId: REPORT_ID,
        name: 'HbA1c',
        value: 5.4,
        unit: '%',
        observedAt: new Date('2025-01-03T00:00:00.000Z'),
        referenceLow: 4,
        referenceHigh: 5.7,
        createdAt: new Date('2025-01-03T00:00:00.000Z')
      }
    ] satisfies StoredBiomarkerRecord[]);

    const dependencies = createDependencies({
      biomarkerRepository: {
        listByUser
      }
    });

    const app = buildApp(dependencies, false);

    try {
      const response = await app.inject({
        method: 'GET',
        url: `/v1/users/${USER_ID}/biomarkers?name=HbA1c`
      });

      expect(response.statusCode).toBe(200);

      const payload: unknown = response.json();
      const parsed = GetBiomarkersResponseSchema.parse(payload);

      expect(parsed.items).toHaveLength(1);
      expect(listByUser).toHaveBeenCalledWith(USER_ID, 'HbA1c');
    } finally {
      await app.close();
    }
  });
});
