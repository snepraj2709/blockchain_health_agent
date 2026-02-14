import type { BiomarkerName } from '@health-agent/shared';

import type { Severity } from './types';

const safePercentDelta = (delta: number, bound: number): number => {
  const denominator = Math.max(Math.abs(bound), Number.EPSILON);
  return (Math.abs(delta) / denominator) * 100;
};

const isEffectivelyEqual = (left: number, right: number): boolean => {
  return Math.abs(left - right) < 1e-9;
};

export const classifySeverity = (
  _biomarkerName: BiomarkerName,
  value: number,
  referenceLow: number | null,
  referenceHigh: number | null,
  percentChange?: number,
  trendThresholdPct = 20
): Severity => {
  void _biomarkerName;

  if (typeof percentChange === 'number') {
    const absolutePercentChange = Math.abs(percentChange);

    if (absolutePercentChange >= 30) {
      return 'HIGH';
    }

    if (absolutePercentChange > trendThresholdPct && absolutePercentChange < 30) {
      return 'MEDIUM';
    }

    if (isEffectivelyEqual(absolutePercentChange, trendThresholdPct)) {
      return 'LOW';
    }

    return 'LOW';
  }

  let deviationPercent = 0;

  if (referenceLow !== null && value < referenceLow) {
    deviationPercent = safePercentDelta(referenceLow - value, referenceLow);
  } else if (referenceHigh !== null && value > referenceHigh) {
    deviationPercent = safePercentDelta(value - referenceHigh, referenceHigh);
  }

  if (deviationPercent >= 20) {
    return 'HIGH';
  }

  if (deviationPercent >= 10 && deviationPercent < 20) {
    return 'MEDIUM';
  }

  return 'LOW';
};
