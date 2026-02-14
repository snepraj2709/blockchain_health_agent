export class ExtractorUnavailableError extends Error {
  public readonly cause?: unknown;

  public constructor(message: string, cause?: unknown) {
    super(message);
    this.name = 'ExtractorUnavailableError';
    this.cause = cause;
  }
}
