import { ExtractorResponseSchema, type NormalizedBiomarker } from '@health-agent/shared';

import { ExtractorUnavailableError } from '../errors';

export interface ExtractInput {
  fileBuffer: Buffer;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  sha256: string;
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
      const response = await fetch(`${normalizedBaseUrl}/extract`, {
        method: 'POST',
        headers: {
          'content-type': 'application/json'
        },
        body: JSON.stringify({
          fileName: input.fileName,
          mimeType: input.mimeType,
          sizeBytes: input.sizeBytes,
          sha256: input.sha256,
          contentBase64: input.fileBuffer.toString('base64')
        }),
        signal: controller.signal
      });

      if (!response.ok) {
        throw new ExtractorUnavailableError(`Extractor responded with status ${response.status}.`);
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
