# Extractor Service Placeholder

This folder is reserved for the report extraction service.

Expected HTTP contract used by API:

- `POST /extract`
- Request JSON:
  - `fileName: string`
  - `mimeType: string`
  - `sizeBytes: number`
  - `sha256: string`
  - `contentBase64: string`
- Response JSON:
  - `biomarkers: NormalizedBiomarker[]`
