import { ExtractorResponseSchema, type NormalizedBiomarker } from '@health-agent/shared';
import { Blob } from 'node:buffer';

import { ExtractorUnavailableError } from '../errors';

export interface ExtractInput {
  fileBuffer: Buffer;
  fileName: string;
  mimeType: string;
  userId?: string;
  reportId?: string;
}

export class ExtractorClient {
  public constructor(
    private readonly baseUrl: string,
    private readonly timeoutMs: number
  ) {}

  public async extract(input: ExtractInput): Promise<NormalizedBiomarker[]> {
    const normalizedBaseUrl = this.baseUrl.replace(/\/$/, '');
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeoutMs);

    try {
      const formData = new FormData();
      formData.append(
        'file',
        new Blob([input.fileBuffer], { type: input.mimeType }),
        input.fileName
      );
      if (input.userId) {
        formData.append('userId', input.userId);
      }
      if (input.reportId) {
        formData.append('reportId', input.reportId);
      }

      const response = await fetch(`${normalizedBaseUrl}/extract`, {
        method: 'POST',
        body: formData,
        signal: controller.signal
      });

      if (!response.ok) {
        const body = await response.text().catch(() => '');
        const suffix = body ? `: ${body}` : '.';
        throw new ExtractorUnavailableError(
          `Extractor responded with status ${response.status}${suffix}`
        );
      }

      const payload: unknown = await response.json();
      const parsed = ExtractorResponseSchema.safeParse(payload);

      if (!parsed.success) {
        throw new ExtractorUnavailableError('Extractor returned an invalid payload.');
      }

      return parsed.data.biomarkers;
    } catch (error) {
      if (error instanceof ExtractorUnavailableError) {
        throw error;
      }

      throw new ExtractorUnavailableError('Extractor request failed.', error);
    } finally {
      clearTimeout(timeoutId);
    }
  }
}
