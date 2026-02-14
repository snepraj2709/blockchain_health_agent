import type { MonitorRunResponse } from '@health-agent/shared';

import type { AlertRepository } from '../repositories/alertRepository';
import type { BiomarkerRepository } from '../repositories/biomarkerRepository';
import type { StoredBiomarkerRecord } from '../types/domain';

export class MonitorService {
  public constructor(
    private readonly biomarkerRepository: BiomarkerRepository,
    private readonly alertRepository: AlertRepository,
    private readonly trendThresholdPct: number
  ) {}

  public async runForUser(userId: string): Promise<MonitorRunResponse> {
    const latestRecords = await this.biomarkerRepository.listLatestTwoByBiomarker(userId);

    let evaluatedBiomarkers = 0;
    let alertsCreated = 0;

    for (const [biomarkerName, records] of latestRecords.entries()) {
      const latest = records[0];

      if (!latest) {
        continue;
      }

      evaluatedBiomarkers += 1;

      if (this.isOutOfRange(latest)) {
        const title = `${biomarkerName} outside reference range`;
        const message = `${biomarkerName} value ${latest.value} ${latest.unit} is outside reference range.`;
        const created = await this.createAlertIfNeeded({
          userId,
          biomarkerName,
          kind: 'out_of_range',
          severity: 'high',
          title,
          message
        });

        if (created) {
          alertsCreated += 1;
        }
      }

      const previous = records[1];

      if (!previous || previous.value === 0) {
        continue;
      }

      const deltaPct = Math.abs(((latest.value - previous.value) / previous.value) * 100);

      if (deltaPct < this.trendThresholdPct) {
        continue;
      }

      const title = `${biomarkerName} trend changed by ${deltaPct.toFixed(1)}%`;
      const message = `${biomarkerName} moved from ${previous.value} ${previous.unit} to ${latest.value} ${latest.unit}.`;
      const created = await this.createAlertIfNeeded({
        userId,
        biomarkerName,
        kind: 'trend',
        severity: 'medium',
        title,
        message
      });

      if (created) {
        alertsCreated += 1;
      }
    }

    return {
      evaluatedBiomarkers,
      alertsCreated
    };
  }

  private isOutOfRange(record: StoredBiomarkerRecord): boolean {
    if (record.referenceLow !== null && record.value < record.referenceLow) {
      return true;
    }

    if (record.referenceHigh !== null && record.value > record.referenceHigh) {
      return true;
    }

    return false;
  }

  private async createAlertIfNeeded(input: {
    userId: string;
    biomarkerName: StoredBiomarkerRecord['name'];
    kind: 'out_of_range' | 'trend';
    severity: 'medium' | 'high';
    title: string;
    message: string;
  }): Promise<boolean> {
    const exists = await this.alertRepository.openAlertExists(
      input.userId,
      input.biomarkerName,
      input.kind,
      input.title
    );

    if (exists) {
      return false;
    }

    await this.alertRepository.create({
      userId: input.userId,
      biomarkerName: input.biomarkerName,
      kind: input.kind,
      severity: input.severity,
      title: input.title,
      message: input.message
    });

    return true;
  }
}
