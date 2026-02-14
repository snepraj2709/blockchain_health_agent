import { MonitoringEngine } from './engine';
import type { PgMonitoringRepository } from './repository';
import type { MonitoringResult } from './rules/types';

export class MonitoringService {
  public constructor(private readonly engine: Pick<MonitoringEngine, 'runMonitoringForUser'>) {}

  public async runForUser(userId: string): Promise<MonitoringResult> {
    return this.engine.runMonitoringForUser(userId);
  }
}

export const buildMonitoringService = (
  repository: PgMonitoringRepository,
  trendThresholdPct: number
): MonitoringService => {
  const engine = new MonitoringEngine(repository, trendThresholdPct);
  return new MonitoringService(engine);
};
