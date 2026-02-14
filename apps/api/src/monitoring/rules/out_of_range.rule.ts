import { classifySeverity } from './severity';
import type { MonitoringAlertCandidate, OutOfRangeRuleInput } from './types';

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

export const evaluateOutOfRangeRule = (
  input: OutOfRangeRuleInput
): MonitoringAlertCandidate | null => {
  const { latestRecord } = input;

  if (latestRecord.referenceLow !== null && latestRecord.value < latestRecord.referenceLow) {
    const severity = classifySeverity(
      latestRecord.name,
      latestRecord.value,
      latestRecord.referenceLow,
      latestRecord.referenceHigh
    );

    return {
      biomarkerName: latestRecord.name,
      kind: 'out_of_range',
      severity,
      title: `${latestRecord.name} below reference range`,
      message: `${latestRecord.name} value ${formatValueWithUnit(latestRecord.value, latestRecord.unit)} is below lower reference limit ${formatValueWithUnit(latestRecord.referenceLow, latestRecord.unit)}.`
    };
  }

  if (latestRecord.referenceHigh !== null && latestRecord.value > latestRecord.referenceHigh) {
    const severity = classifySeverity(
      latestRecord.name,
      latestRecord.value,
      latestRecord.referenceLow,
      latestRecord.referenceHigh
    );

    return {
      biomarkerName: latestRecord.name,
      kind: 'out_of_range',
      severity,
      title: `${latestRecord.name} above reference range`,
      message: `${latestRecord.name} value ${formatValueWithUnit(latestRecord.value, latestRecord.unit)} exceeds upper reference limit ${formatValueWithUnit(latestRecord.referenceHigh, latestRecord.unit)}.`
    };
  }

  return null;
};
