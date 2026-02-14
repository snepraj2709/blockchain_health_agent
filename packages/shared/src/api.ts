import { z } from 'zod';

import {
  AlertSchema,
  BiomarkerNameSchema,
  BiomarkerRecordSchema,
  NormalizedBiomarkerSchema
} from './biomarkers';

export const UserIdParamSchema = z.object({
  userId: z.string().uuid()
});

export const UploadReportMultipartFieldsSchema = z.object({
  userId: z.string().uuid()
});

export const UploadReportResponseSchema = z.object({
  reportId: z.string().uuid(),
  userId: z.string().uuid(),
  fileName: z.string().min(1),
  ingestedCount: z.number().int().nonnegative(),
  createdAt: z.string().datetime()
});

export type UploadReportResponse = z.infer<typeof UploadReportResponseSchema>;

export const ExtractorResponseSchema = z.object({
  biomarkers: z.array(NormalizedBiomarkerSchema)
});

export type ExtractorResponse = z.infer<typeof ExtractorResponseSchema>;

export const GetBiomarkersQuerySchema = z.object({
  name: BiomarkerNameSchema.optional()
});

export const GetBiomarkersResponseSchema = z.object({
  items: z.array(BiomarkerRecordSchema)
});

export type GetBiomarkersResponse = z.infer<typeof GetBiomarkersResponseSchema>;

export const GetAlertsResponseSchema = z.object({
  items: z.array(AlertSchema)
});

export type GetAlertsResponse = z.infer<typeof GetAlertsResponseSchema>;

export const MonitorRunResponseSchema = z.object({
  evaluatedBiomarkers: z.number().int().nonnegative(),
  alertsCreated: z.number().int().nonnegative(),
  alertsSkippedAsDuplicate: z.number().int().nonnegative()
});

export type MonitorRunResponse = z.infer<typeof MonitorRunResponseSchema>;
