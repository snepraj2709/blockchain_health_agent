import { describe, expect, it } from 'vitest';

import {
  AlertSchema,
  ExtractorResponseSchema,
  GetBiomarkersQuerySchema,
  MonitorRunResponseSchema,
  NormalizedBiomarkerSchema,
  UploadReportMultipartFieldsSchema
} from './index';

describe('shared schemas', () => {
  it('accepts a normalized biomarker payload', () => {
    const parsed = NormalizedBiomarkerSchema.parse({
      name: 'HbA1c',
      value: 5.6,
      unit: '%',
      observedAt: '2025-01-01T10:00:00.000Z',
      referenceLow: 4,
      referenceHigh: 5.7
    });

    expect(parsed.name).toBe('HbA1c');
  });

  it('rejects invalid biomarker name in query params', () => {
    const parsed = GetBiomarkersQuerySchema.safeParse({ name: 'Ferritin' });

    expect(parsed.success).toBe(false);
  });

  it('requires a UUID userId for report upload fields', () => {
    const parsed = UploadReportMultipartFieldsSchema.safeParse({ userId: 'not-a-uuid' });

    expect(parsed.success).toBe(false);
  });

  it('validates extractor response and monitor response shapes', () => {
    const extractor = ExtractorResponseSchema.parse({
      biomarkers: [
        {
          name: 'LDL',
          value: 100,
          unit: 'mg/dL',
          observedAt: '2025-01-01T10:00:00.000Z'
        }
      ]
    });

    const monitor = MonitorRunResponseSchema.parse({
      evaluatedBiomarkers: 2,
      alertsCreated: 1,
      alertsSkippedAsDuplicate: 0
    });

    expect(extractor.biomarkers).toHaveLength(1);
    expect(monitor.alertsCreated).toBe(1);
  });

  it('validates alert schema with uppercase severity', () => {
    const alert = AlertSchema.parse({
      id: 'd6a32028-ef42-4f4a-b191-f6d95e340d31',
      userId: 'f0d5f414-2548-4f7b-9d36-91f4a1d8b92e',
      biomarkerName: 'HbA1c',
      severity: 'HIGH',
      kind: 'out_of_range',
      message: 'HbA1c value 6.2% exceeds upper reference limit 5.6%.',
      status: 'open',
      createdAt: '2025-01-01T10:00:00.000Z'
    });

    expect(alert.severity).toBe('HIGH');
  });
});
