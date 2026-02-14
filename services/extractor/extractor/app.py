from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from extractor.models import ExtractMeta, ExtractResponse, NormalizedBiomarker
from extractor.parse.pdf_text import parse_pdf_content
from extractor.parse.rules import (
    deduplicate_candidates,
    extract_candidates_from_tables,
    extract_candidates_from_text,
    parse_report_date,
)


@dataclass(slots=True)
class Settings:
    max_pdf_mb: float
    request_timeout_sec: float
    llm_fallback_enabled: bool
    llm_provider: str | None
    llm_model: str | None
    llm_api_key: str | None
    llm_confidence_threshold: float
    llm_timeout_sec: float

    @property
    def max_pdf_bytes(self) -> int:
        return int(self.max_pdf_mb * 1024 * 1024)


@dataclass(slots=True)
class DeterministicResult:
    biomarkers: list[NormalizedBiomarker]
    pages: int
    confidence: float
    warnings: list[str]
    full_text: str


def _to_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        max_pdf_mb=float(os.getenv('EXTRACTOR_MAX_PDF_MB', '10')),
        request_timeout_sec=float(os.getenv('EXTRACTOR_REQUEST_TIMEOUT_SEC', '20')),
        llm_fallback_enabled=_to_bool(
            os.getenv('EXTRACTOR_LLM_FALLBACK_ENABLED'),
            default=False,
        ),
        llm_provider=os.getenv('EXTRACTOR_LLM_PROVIDER'),
        llm_model=os.getenv('EXTRACTOR_LLM_MODEL'),
        llm_api_key=os.getenv('EXTRACTOR_LLM_API_KEY'),
        llm_confidence_threshold=float(
            os.getenv('EXTRACTOR_LLM_FALLBACK_CONFIDENCE_THRESHOLD', '0.65')
        ),
        llm_timeout_sec=float(os.getenv('EXTRACTOR_LLM_TIMEOUT_SEC', '20')),
    )


logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO').upper(), format='%(message)s')
logger = logging.getLogger('extractor')

app = FastAPI(title='health-agent-extractor', version='0.1.0')


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.post('/extract')
async def extract(
    file: UploadFile = File(...),
    userId: str | None = Form(default=None),
    reportId: str | None = Form(default=None),
) -> JSONResponse:
    del userId, reportId
    started_at = time.monotonic()

    settings = get_settings()

    content_type = (file.content_type or '').lower()
    if content_type not in {'application/pdf', 'application/x-pdf'}:
        _log_event(
            logging.WARNING,
            'extract request rejected',
            parser='deterministic',
            pages=0,
            warnings=[],
            duration_ms=_duration_ms(started_at),
            error_type='invalid_file_type',
            error_message='Only PDF uploads are supported.',
        )
        raise HTTPException(
            status_code=400,
            detail={
                'error': 'invalid_file_type',
                'message': 'Only PDF uploads are supported.',
            },
        )

    try:
        pdf_bytes = await _read_file_limited(file, settings.max_pdf_bytes)
    except HTTPException as exc:
        _log_event(
            logging.WARNING,
            'extract request rejected',
            parser='deterministic',
            pages=0,
            warnings=[],
            duration_ms=_duration_ms(started_at),
            error_type='request_validation_error',
            error_message=str(exc.detail),
        )
        raise

    try:
        deterministic = await asyncio.wait_for(
            asyncio.to_thread(_run_deterministic_extraction, pdf_bytes),
            timeout=settings.request_timeout_sec,
        )
    except TimeoutError as exc:
        _log_event(
            logging.ERROR,
            'extract request failed',
            parser='deterministic',
            pages=0,
            warnings=[],
            duration_ms=_duration_ms(started_at),
            error_type='extractor_timeout',
            error_message='PDF extraction timed out.',
        )
        raise HTTPException(
            status_code=504,
            detail={
                'error': 'extractor_timeout',
                'message': 'PDF extraction timed out.',
            },
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _log_event(
            logging.ERROR,
            'extract request failed',
            parser='deterministic',
            pages=0,
            warnings=[],
            duration_ms=_duration_ms(started_at),
            error_type='extractor_parse_error',
            error_message=str(exc),
        )
        raise HTTPException(
            status_code=422,
            detail={
                'error': 'extractor_parse_error',
                'message': f'Unable to parse PDF: {exc}',
            },
        ) from exc

    should_try_fallback = (
        settings.llm_fallback_enabled
        and (
            len(deterministic.biomarkers) == 0
            or deterministic.confidence < settings.llm_confidence_threshold
        )
    )

    if should_try_fallback:
        deterministic.warnings.append('Triggered LLM fallback due to low deterministic confidence.')
        llm_result = await _run_llm_fallback(
            source_text=deterministic.full_text,
            pages=deterministic.pages,
            warnings=list(deterministic.warnings),
            settings=settings,
        )
        if llm_result is not None:
            _log_event(
                logging.INFO,
                'extract request completed',
                parser='llm_fallback',
                pages=llm_result.meta.pages,
                warnings=llm_result.meta.warnings,
                warnings_count=len(llm_result.meta.warnings),
                biomarker_count=len(llm_result.biomarkers),
                duration_ms=_duration_ms(started_at),
            )
            return JSONResponse(status_code=200, content=llm_result.model_dump(mode='json'))

        deterministic.warnings.append(
            'LLM fallback failed or returned invalid output; using deterministic result.'
        )

    if not deterministic.biomarkers:
        _log_event(
            logging.WARNING,
            'extract request produced no biomarkers',
            parser='deterministic',
            pages=deterministic.pages,
            warnings=deterministic.warnings,
            warnings_count=len(deterministic.warnings),
            duration_ms=_duration_ms(started_at),
            error_type='no_biomarkers_found',
            error_message='Could not confidently extract at least one biomarker from this PDF.',
        )
        raise HTTPException(
            status_code=422,
            detail={
                'error': 'no_biomarkers_found',
                'message': 'Could not confidently extract at least one biomarker from this PDF.',
            },
        )

    response = ExtractResponse(
        biomarkers=deterministic.biomarkers,
        meta=ExtractMeta(
            parser='deterministic',
            pages=deterministic.pages,
            confidence=round(deterministic.confidence, 4),
            warnings=deterministic.warnings,
        ),
    )

    _log_event(
        logging.INFO,
        'extract request completed',
        parser='deterministic',
        pages=response.meta.pages,
        warnings=response.meta.warnings,
        warnings_count=len(response.meta.warnings),
        biomarker_count=len(response.biomarkers),
        duration_ms=_duration_ms(started_at),
    )

    return JSONResponse(status_code=200, content=response.model_dump(mode='json'))


def _duration_ms(started_at: float) -> int:
    return int((time.monotonic() - started_at) * 1000)


def _log_event(level: int, message: str, **fields: Any) -> None:
    payload = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        **fields,
    }
    logger.log(level, json.dumps({'message': message, **payload}, ensure_ascii=True))


async def _read_file_limited(file: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total_size = 0

    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break

        total_size += len(chunk)
        if total_size > max_bytes:
            raise HTTPException(
                status_code=413,
                detail={
                    'error': 'file_too_large',
                    'message': f'PDF exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.',
                },
            )

        chunks.append(chunk)

    if total_size == 0:
        raise HTTPException(
            status_code=400,
            detail={
                'error': 'empty_file',
                'message': 'Uploaded PDF is empty.',
            },
        )

    return b''.join(chunks)


def _run_deterministic_extraction(pdf_bytes: bytes) -> DeterministicResult:
    parsed = parse_pdf_content(pdf_bytes)

    table_candidates = extract_candidates_from_tables(parsed.tables)
    text_candidates = extract_candidates_from_text(parsed.page_texts)

    merged_candidates, dedupe_warnings = deduplicate_candidates(
        table_candidates + text_candidates,
    )

    observed_at = parse_report_date(parsed.page_texts)
    warnings = list(dedupe_warnings)

    if observed_at is None:
        observed_at = _utc_midnight_today()
        warnings.append(
            'No report date found in PDF. Used current UTC date at midnight for observedAt.'
        )

    biomarkers = [
        NormalizedBiomarker(
            name=candidate.name,
            value=float(candidate.value),
            unit=candidate.unit,
            observedAt=observed_at,
            referenceLow=(
                float(candidate.reference_low)
                if candidate.reference_low is not None
                else None
            ),
            referenceHigh=(
                float(candidate.reference_high)
                if candidate.reference_high is not None
                else None
            ),
        )
        for candidate in merged_candidates
    ]

    confidence = 0.0
    if merged_candidates:
        confidence = sum(item.confidence for item in merged_candidates) / len(merged_candidates)

    return DeterministicResult(
        biomarkers=biomarkers,
        pages=max(parsed.pages, 1),
        confidence=min(max(confidence, 0.0), 1.0),
        warnings=warnings,
        full_text=parsed.full_text,
    )


def _utc_midnight_today() -> datetime:
    now = datetime.now(tz=timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


async def _run_llm_fallback(
    source_text: str,
    pages: int,
    warnings: list[str],
    settings: Settings,
) -> ExtractResponse | None:
    if not settings.llm_provider or not settings.llm_model or not settings.llm_api_key:
        return None

    if settings.llm_provider not in {'openai', 'anthropic'}:
        return None

    prompt = _build_llm_prompt(source_text, pages)

    try:
        if settings.llm_provider == 'openai':
            raw_content = await _call_openai(prompt, settings)
        else:
            raw_content = await _call_anthropic(prompt, settings)

        parsed_json = _extract_json(raw_content)
        if parsed_json is None:
            return None

        parsed_json.setdefault('meta', {})
        parsed_json['meta']['parser'] = 'llm_fallback'
        parsed_json['meta'].setdefault('pages', pages)
        parsed_json['meta'].setdefault('confidence', 0.5)
        parsed_json['meta'].setdefault('warnings', warnings)

        validated = ExtractResponse.model_validate(parsed_json)
        return validated
    except Exception:  # noqa: BLE001
        return None


async def _call_openai(prompt: str, settings: Settings) -> str:
    payload: dict[str, Any] = {
        'model': settings.llm_model,
        'messages': [
            {
                'role': 'system',
                'content': (
                    'You extract biomarker values from lab report text. '
                    'Return strict JSON only that matches the expected schema.'
                ),
            },
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0,
        'response_format': {'type': 'json_object'},
    }

    async with httpx.AsyncClient(timeout=settings.llm_timeout_sec) as client:
        response = await client.post(
            'https://api.openai.com/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {settings.llm_api_key}',
                'Content-Type': 'application/json',
            },
            json=payload,
        )

    response.raise_for_status()
    body = response.json()
    content = body['choices'][0]['message']['content']

    if isinstance(content, list):
        return ''.join(
            item.get('text', '')
            for item in content
            if isinstance(item, dict)
        )

    return str(content)


async def _call_anthropic(prompt: str, settings: Settings) -> str:
    payload = {
        'model': settings.llm_model,
        'max_tokens': 1200,
        'temperature': 0,
        'messages': [{'role': 'user', 'content': prompt}],
    }

    async with httpx.AsyncClient(timeout=settings.llm_timeout_sec) as client:
        response = await client.post(
            'https://api.anthropic.com/v1/messages',
            headers={
                'x-api-key': settings.llm_api_key,
                'anthropic-version': '2023-06-01',
                'content-type': 'application/json',
            },
            json=payload,
        )

    response.raise_for_status()
    body = response.json()
    content_blocks = body.get('content', [])
    text_parts = [
        block.get('text', '')
        for block in content_blocks
        if isinstance(block, dict)
    ]
    return '\n'.join(text_parts)


def _build_llm_prompt(source_text: str, pages: int) -> str:
    return (
        'Extract biomarker values from this lab report text. '\
        'Allowed biomarker names: HbA1c, LDL, HDL, Triglycerides, FastingGlucose, TSH, T3, T4, '\
        'VitaminD, VitaminB12, Creatinine, ALT, AST, Hemoglobin, WBC, Platelet. '\
        'Return strict JSON with shape '\
        '{"biomarkers": [{"name":...,"value":...,"unit":...,"observedAt":...,"referenceLow":...,"referenceHigh":...}], '\
        '"meta": {"parser": "llm_fallback", "pages": number, "confidence": 0-1, "warnings": []}}. '\
        f'PDF pages: {pages}. '\
        f'Text:\n{source_text[:20000]}'
    )


def _extract_json(raw_content: str) -> dict[str, Any] | None:
    content = raw_content.strip()

    try:
        loaded = json.loads(content)
        if isinstance(loaded, dict):
            return loaded
    except json.JSONDecodeError:
        pass

    start = content.find('{')
    end = content.rfind('}')
    if start == -1 or end == -1 or end <= start:
        return None

    try:
        loaded = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return None

    return loaded if isinstance(loaded, dict) else None
