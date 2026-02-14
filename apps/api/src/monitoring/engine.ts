import { evaluateOutOfRangeRule } from './rules/out_of_range.rule';
import { evaluateTrendRule } from './rules/trend.rule';
import type { MonitoringAlertCandidate, MonitoringResult, TrendRuleInput } from './rules/types';
import type { MonitoringRepository } from './repository';

export class MonitoringEngine {
  public constructor(
    private readonly repository: MonitoringRepository,
    private readonly trendThresholdPct: number
  ) {}

  public async runMonitoringForUser(userId: string): Promise<MonitoringResult> {
    const groupedRecords = await this.repository.getBiomarkersGroupedByName(userId);

    const result: MonitoringResult = {
      evaluatedBiomarkers: 0,
      alertsCreated: 0,
      alertsSkippedAsDuplicate: 0
    };

    for (const records of groupedRecords.values()) {
      const latestRecord = records[0];
      if (!latestRecord) {
        continue;
      }

      result.evaluatedBiomarkers += 1;

      const outOfRangeCandidate = evaluateOutOfRangeRule({ latestRecord });
      if (outOfRangeCandidate) {
        await this.persistAlertCandidate(userId, outOfRangeCandidate, result);
      }

      const previousRecord = records[1];
      if (!previousRecord) {
        continue;
      }

      const trendCandidate = evaluateTrendRule({
        latestRecord,
        previousRecord,
        trendThresholdPct: this.trendThresholdPct
      } satisfies TrendRuleInput);

      if (trendCandidate) {
        await this.persistAlertCandidate(userId, trendCandidate, result);
      }
    }

    return result;
  }

  private async persistAlertCandidate(
    userId: string,
    candidate: MonitoringAlertCandidate,
    result: MonitoringResult
  ): Promise<void> {
    const duplicateExists = await this.repository.findDuplicateOpenAlert(
      userId,
      candidate.biomarkerName,
      candidate.kind,
      candidate.severity,
      candidate.message
    );

    if (duplicateExists) {
      result.alertsSkippedAsDuplicate += 1;
      return;
    }

    await this.repository.insertAlert({
      userId,
      biomarkerName: candidate.biomarkerName,
      kind: candidate.kind,
      severity: candidate.severity,
      title: candidate.title,
      message: candidate.message
    });

    result.alertsCreated += 1;
  }
}

export const runMonitoringForUser = async (
  engine: Pick<MonitoringEngine, 'runMonitoringForUser'>,
  userId: string
): Promise<MonitoringResult> => {
  return engine.runMonitoringForUser(userId);
};
