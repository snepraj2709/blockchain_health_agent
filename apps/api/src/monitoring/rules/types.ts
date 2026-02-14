import type { BiomarkerName } from '@health-agent/shared';

import type { StoredBiomarkerRecord } from '../../types/domain';

export type Severity = 'LOW' | 'MEDIUM' | 'HIGH';
export type MonitoringKind = 'out_of_range' | 'trend';

export interface MonitoringResult {
  evaluatedBiomarkers: number;
  alertsCreated: number;
  alertsSkippedAsDuplicate: number;
}

export interface MonitoringAlertCandidate {
  biomarkerName: BiomarkerName;
  kind: MonitoringKind;
  severity: Severity;
  title: string;
  message: string;
}

export interface OutOfRangeRuleInput {
  latestRecord: StoredBiomarkerRecord;
}

export interface TrendRuleInput {
  latestRecord: StoredBiomarkerRecord;
  previousRecord: StoredBiomarkerRecord;
  trendThresholdPct: number;
}

export interface MonitoringRepositoryAlertInput {
  userId: string;
  biomarkerName: BiomarkerName;
  kind: MonitoringKind;
  severity: Severity;
  title: string;
  message: string;
}
