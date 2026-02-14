import { classifySeverity } from './severity';
import type { MonitoringAlertCandidate, TrendRuleInput } from './types';

const formatNumber = (value: number): string => {
  return Number.isInteger(value) ? value.toString() : value.toFixed(2).replace(/\.00$/, '');
};

const formatValueWithUnit = (value: number, unit: string): string => {
  const normalizedUnit = unit.trim();
  if (normalizedUnit === '%') {
    return `${formatNumber(value)}%`;
  }

  return `${formatNumber(value)} ${normalizedUnit}`;
};

const formatPercent = (value: number): string => {
  return value.toFixed(1).replace(/\.0$/, '');
};

export const evaluateTrendRule = (input: TrendRuleInput): MonitoringAlertCandidate | null => {
  const { latestRecord, previousRecord, trendThresholdPct } = input;

  if (previousRecord.value === 0) {
    return null;
  }

  const percentChange =
    ((latestRecord.value - previousRecord.value) / Math.abs(previousRecord.value)) * 100;
  const absolutePercentChange = Math.abs(percentChange);

  if (absolutePercentChange < trendThresholdPct) {
    return null;
  }

  const severity = classifySeverity(
    latestRecord.name,
    latestRecord.value,
    latestRecord.referenceLow,
    latestRecord.referenceHigh,
    absolutePercentChange,
    trendThresholdPct
  );

  const direction = percentChange >= 0 ? 'increased' : 'decreased';

  return {
    biomarkerName: latestRecord.name,
    kind: 'trend',
    severity,
    title: `${latestRecord.name} trend ${direction}`,
    message: `${latestRecord.name} ${direction} by ${formatPercent(absolutePercentChange)}% from previous measurement (${formatValueWithUnit(previousRecord.value, previousRecord.unit)} → ${formatValueWithUnit(latestRecord.value, latestRecord.unit)}).`
  };
};
