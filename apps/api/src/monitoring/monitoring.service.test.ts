import type { BiomarkerName } from '@health-agent/shared';
import { describe, expect, it } from 'vitest';

import { MonitoringEngine } from './engine';
import { MonitoringService } from './monitoring.service';
import type { MonitoringRepository } from './repository';
import { classifySeverity } from './rules/severity';
import type { MonitoringKind, MonitoringRepositoryAlertInput, Severity } from './rules/types';
import type { StoredBiomarkerRecord } from '../types/domain';

const baseRecord = (overrides: Partial<StoredBiomarkerRecord>): StoredBiomarkerRecord => {
  return {
    id: '11111111-1111-4111-8111-111111111111',
    userId: '22222222-2222-4222-8222-222222222222',
    reportId: '33333333-3333-4333-8333-333333333333',
    name: 'HbA1c',
    value: 5.2,
    unit: '%',
    observedAt: new Date('2026-02-14T00:00:00.000Z'),
    referenceLow: null,
    referenceHigh: null,
    createdAt: new Date('2026-02-14T00:00:00.000Z'),
    ...overrides
  };
};

class FakeMonitoringRepository implements MonitoringRepository {
  public insertedAlerts: MonitoringRepositoryAlertInput[] = [];

  public constructor(
    private readonly groupedRecords: Map<BiomarkerName, StoredBiomarkerRecord[]>,
    private readonly duplicatePredicate: (input: {
      userId: string;
      biomarkerName: BiomarkerName;
      kind: MonitoringKind;
      severity: Severity;
      message: string;
    }) => boolean = () => false
  ) {}

  public getBiomarkersGroupedByName(): Promise<Map<BiomarkerName, StoredBiomarkerRecord[]>> {
    return Promise.resolve(this.groupedRecords);
  }

  public getLatestTwoBiomarkers(
    _userId: string,
    biomarkerName: BiomarkerName
  ): Promise<StoredBiomarkerRecord[]> {
    return Promise.resolve(this.groupedRecords.get(biomarkerName) ?? []);
  }

  public findDuplicateOpenAlert(
    userId: string,
    biomarkerName: BiomarkerName,
    kind: MonitoringKind,
    severity: Severity,
    message: string
  ): Promise<boolean> {
    return Promise.resolve(
      this.duplicatePredicate({ userId, biomarkerName, kind, severity, message })
    );
  }

  public insertAlert(input: MonitoringRepositoryAlertInput): Promise<void> {
    this.insertedAlerts.push(input);
    return Promise.resolve();
  }
}

const buildService = (
  groupedRecords: Map<BiomarkerName, StoredBiomarkerRecord[]>,
  duplicatePredicate?: ConstructorParameters<typeof FakeMonitoringRepository>[1]
): { service: MonitoringService; repository: FakeMonitoringRepository } => {
  const repository = new FakeMonitoringRepository(groupedRecords, duplicatePredicate);
  const engine = new MonitoringEngine(repository, 20);

  return {
    repository,
    service: new MonitoringService(engine)
  };
};

describe('MonitoringService', () => {
  it('creates an out-of-range alert', async () => {
    const latest = baseRecord({ value: 7.0, referenceLow: 4, referenceHigh: 5.6 });

    const { service, repository } = buildService(new Map([['HbA1c', [latest]]]));
    const result = await service.runForUser(latest.userId);

    expect(result).toEqual({
      evaluatedBiomarkers: 1,
      alertsCreated: 1,
      alertsSkippedAsDuplicate: 0
    });

    expect(repository.insertedAlerts[0]?.kind).toBe('out_of_range');
    expect(repository.insertedAlerts[0]?.severity).toBe('HIGH');
    expect(repository.insertedAlerts[0]?.message).toContain('exceeds upper reference limit');
  });

  it('creates a trend alert', async () => {
    const latest = baseRecord({ value: 6.2, referenceLow: null, referenceHigh: null });
    const previous = baseRecord({
      id: '44444444-4444-4444-8444-444444444444',
      value: 5.0,
      observedAt: new Date('2026-01-14T00:00:00.000Z')
    });

    const { service, repository } = buildService(new Map([['HbA1c', [latest, previous]]]));
    const result = await service.runForUser(latest.userId);

    expect(result.alertsCreated).toBe(1);
    expect(repository.insertedAlerts[0]?.kind).toBe('trend');
    expect(repository.insertedAlerts[0]?.message).toContain('increased by 24%');
  });

  it('creates no alert when values are within thresholds', async () => {
    const latest = baseRecord({ value: 5.1, referenceLow: 4.0, referenceHigh: 5.6 });
    const previous = baseRecord({
      id: '55555555-5555-4555-8555-555555555555',
      value: 5.0,
      observedAt: new Date('2026-01-14T00:00:00.000Z')
    });

    const { service, repository } = buildService(new Map([['HbA1c', [latest, previous]]]));
    const result = await service.runForUser(latest.userId);

    expect(result).toEqual({
      evaluatedBiomarkers: 1,
      alertsCreated: 0,
      alertsSkippedAsDuplicate: 0
    });
    expect(repository.insertedAlerts).toHaveLength(0);
  });

  it('skips duplicate alerts', async () => {
    const latest = baseRecord({ value: 6.2, referenceLow: 4, referenceHigh: 5.6 });

    const { service, repository } = buildService(new Map([['HbA1c', [latest]]]), () => true);

    const result = await service.runForUser(latest.userId);

    expect(result).toEqual({
      evaluatedBiomarkers: 1,
      alertsCreated: 0,
      alertsSkippedAsDuplicate: 1
    });
    expect(repository.insertedAlerts).toHaveLength(0);
  });

  it('classifies severity correctly', () => {
    expect(classifySeverity('LDL', 130, null, 100)).toBe('HIGH');
    expect(classifySeverity('LDL', 111, null, 100)).toBe('MEDIUM');
    expect(classifySeverity('HbA1c', 6.2, null, null, 20, 20)).toBe('LOW');
    expect(classifySeverity('HbA1c', 6.2, null, null, 25, 20)).toBe('MEDIUM');
    expect(classifySeverity('HbA1c', 6.2, null, null, 30, 20)).toBe('HIGH');
  });
});
