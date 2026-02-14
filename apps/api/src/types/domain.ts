import type { AlertKind, AlertSeverity, AlertStatus, BiomarkerName } from '@health-agent/shared';

export interface StoredReport {
  id: string;
  userId: string;
  fileName: string;
  createdAt: Date;
}

export interface StoredBiomarkerRecord {
  id: string;
  userId: string;
  reportId: string;
  name: BiomarkerName;
  value: number;
  unit: string;
  observedAt: Date;
  referenceLow: number | null;
  referenceHigh: number | null;
  createdAt: Date;
}

export interface StoredAlert {
  id: string;
  userId: string;
  biomarkerName: BiomarkerName;
  kind: AlertKind;
  severity: AlertSeverity;
  title: string;
  message: string;
  status: AlertStatus;
  createdAt: Date;
  updatedAt: Date;
}
