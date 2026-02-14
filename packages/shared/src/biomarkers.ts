import { z } from 'zod';

export const BiomarkerNameSchema = z.enum([
  'HbA1c',
  'LDL',
  'HDL',
  'Triglycerides',
  'FastingGlucose',
  'TSH',
  'T3',
  'T4',
  'VitaminD',
  'VitaminB12',
  'Creatinine',
  'ALT',
  'AST',
  'Hemoglobin',
  'WBC',
  'Platelet'
]);

export type BiomarkerName = z.infer<typeof BiomarkerNameSchema>;

export const NormalizedBiomarkerSchema = z.object({
  name: BiomarkerNameSchema,
  value: z.number().finite(),
  unit: z.string().min(1),
  observedAt: z.string().datetime(),
  referenceLow: z.number().finite().nullable().optional(),
  referenceHigh: z.number().finite().nullable().optional()
});

export type NormalizedBiomarker = z.infer<typeof NormalizedBiomarkerSchema>;

export const BiomarkerRecordSchema = z.object({
  id: z.string().uuid(),
  userId: z.string().uuid(),
  reportId: z.string().uuid(),
  name: BiomarkerNameSchema,
  value: z.number().finite(),
  unit: z.string().min(1),
  observedAt: z.string().datetime(),
  referenceLow: z.number().finite().nullable(),
  referenceHigh: z.number().finite().nullable(),
  createdAt: z.string().datetime()
});

export type BiomarkerRecord = z.infer<typeof BiomarkerRecordSchema>;

export const AlertKindSchema = z.enum(['out_of_range', 'trend']);
export type AlertKind = z.infer<typeof AlertKindSchema>;

export const AlertSeveritySchema = z.enum(['low', 'medium', 'high']);
export type AlertSeverity = z.infer<typeof AlertSeveritySchema>;

export const AlertStatusSchema = z.enum(['open', 'resolved']);
export type AlertStatus = z.infer<typeof AlertStatusSchema>;

export const AlertSchema = z.object({
  id: z.string().uuid(),
  userId: z.string().uuid(),
  biomarkerName: BiomarkerNameSchema,
  kind: AlertKindSchema,
  severity: AlertSeveritySchema,
  title: z.string().min(1),
  message: z.string().min(1),
  status: AlertStatusSchema,
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime()
});

export type Alert = z.infer<typeof AlertSchema>;
