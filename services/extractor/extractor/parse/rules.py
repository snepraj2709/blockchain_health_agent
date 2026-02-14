from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from extractor.models import BiomarkerName

from .normalize import (
    canonicalize_biomarker_name,
    extract_unit,
    normalize_unit,
    parse_float,
    parse_reference_range,
)

DATE_LABEL_PATTERN = re.compile(
    r'(?i)(?:report\s*date|sample\s*collected(?:\s*on)?|collected(?:\s*on)?|collection\s*date)\s*[:\-]?\s*([^\n|]+)'
)
DATE_TOKEN_PATTERN = re.compile(
    r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{2,4}|\d{1,2}-[A-Za-z]{3,9}-\d{2,4})'
)

DATE_FORMATS = (
    '%d/%m/%Y',
    '%d-%m-%Y',
    '%d/%m/%y',
    '%d-%m-%y',
    '%Y/%m/%d',
    '%Y-%m-%d',
    '%d %b %Y',
    '%d %B %Y',
    '%d %b %y',
    '%d %B %y',
    '%d-%b-%Y',
    '%d-%B-%Y',
)


@dataclass(slots=True)
class RawBiomarkerCandidate:
    name: BiomarkerName
    value: float
    unit: str
    reference_low: float | None
    reference_high: float | None
    confidence: float
    order: int


def _non_empty_cells(row: Iterable[str | None]) -> list[str]:
    cells: list[str] = []
    for cell in row:
        cleaned = (cell or '').strip()
        if cleaned:
            cells.append(cleaned)
    return cells


def _extract_value_from_cells(cells: list[str], row_text: str) -> float | None:
    for cell in cells:
        value = parse_float(cell)
        if value is not None:
            return value
    return parse_float(row_text)


def _extract_unit_from_cells(cells: list[str], row_text: str, name: BiomarkerName) -> str:
    for cell in cells:
        unit = extract_unit(cell)
        if unit:
            return normalize_unit(unit, name)

    inline_unit = extract_unit(row_text)
    return normalize_unit(inline_unit, name)


def _extract_reference_range(cells: list[str], row_text: str) -> tuple[float | None, float | None]:
    for cell in cells:
        low, high = parse_reference_range(cell)
        if low is not None or high is not None:
            return low, high

    return parse_reference_range(row_text)


def extract_candidates_from_tables(tables: list[list[list[str]]]) -> list[RawBiomarkerCandidate]:
    candidates: list[RawBiomarkerCandidate] = []
    order = 0

    for table in tables:
        for row in table:
            order += 1
            cells = _non_empty_cells(row)
            if not cells:
                continue

            row_text = ' | '.join(cells)
            biomarker_name: BiomarkerName | None = None
            name_idx = 0

            for idx, cell in enumerate(cells):
                resolved = canonicalize_biomarker_name(cell)
                if resolved:
                    biomarker_name = resolved
                    name_idx = idx
                    break

            if biomarker_name is None:
                biomarker_name = canonicalize_biomarker_name(row_text)
                name_idx = -1

            if biomarker_name is None:
                continue

            ordered_cells = (
                cells[name_idx + 1 :] + cells[: name_idx + 1]
                if name_idx >= 0
                else cells
            )

            value = _extract_value_from_cells(ordered_cells, row_text)
            if value is None:
                continue

            unit = _extract_unit_from_cells(ordered_cells, row_text, biomarker_name)
            ref_low, ref_high = _extract_reference_range(ordered_cells, row_text)

            confidence = 0.72
            if ref_low is not None or ref_high is not None:
                confidence += 0.12
            if unit:
                confidence += 0.08

            candidates.append(
                RawBiomarkerCandidate(
                    name=biomarker_name,
                    value=value,
                    unit=unit,
                    reference_low=ref_low,
                    reference_high=ref_high,
                    confidence=min(confidence, 0.97),
                    order=order,
                )
            )

    return candidates


def extract_candidates_from_text(page_texts: list[str]) -> list[RawBiomarkerCandidate]:
    candidates: list[RawBiomarkerCandidate] = []
    order = 10_000

    for page_text in page_texts:
        lines = [line.strip() for line in page_text.splitlines() if line.strip()]

        for idx, line in enumerate(lines):
            order += 1
            biomarker_name = canonicalize_biomarker_name(line)
            if biomarker_name is None:
                continue

            context = line
            if idx + 1 < len(lines):
                context = f'{line} {lines[idx + 1]}'

            value = parse_float(line)
            if value is None:
                value = parse_float(context)
            if value is None:
                continue

            unit = extract_unit(line) or extract_unit(context)
            normalized_unit = normalize_unit(unit, biomarker_name)
            ref_low, ref_high = parse_reference_range(line)
            if ref_low is None and ref_high is None:
                ref_low, ref_high = parse_reference_range(context)

            confidence = 0.58
            if ref_low is not None or ref_high is not None:
                confidence += 0.12
            if unit:
                confidence += 0.1

            candidates.append(
                RawBiomarkerCandidate(
                    name=biomarker_name,
                    value=value,
                    unit=normalized_unit,
                    reference_low=ref_low,
                    reference_high=ref_high,
                    confidence=min(confidence, 0.9),
                    order=order,
                )
            )

    return candidates


def deduplicate_candidates(
    candidates: list[RawBiomarkerCandidate],
) -> tuple[list[RawBiomarkerCandidate], list[str]]:
    selected: dict[BiomarkerName, RawBiomarkerCandidate] = {}
    duplicate_names: set[BiomarkerName] = set()

    for candidate in candidates:
        existing = selected.get(candidate.name)
        if existing is None:
            selected[candidate.name] = candidate
            continue

        duplicate_names.add(candidate.name)
        if candidate.confidence > existing.confidence:
            selected[candidate.name] = candidate
        elif candidate.confidence == existing.confidence and candidate.order > existing.order:
            selected[candidate.name] = candidate

    warnings = [
        f'Duplicate biomarker {name.value} found. Kept highest-confidence/latest occurrence.'
        for name in sorted(duplicate_names, key=lambda item: item.value)
    ]

    ordered = sorted(selected.values(), key=lambda item: item.order)
    return ordered, warnings


def parse_report_date(page_texts: list[str]) -> datetime | None:
    full_text = '\n'.join(page_texts)

    for label_match in DATE_LABEL_PATTERN.finditer(full_text):
        raw_segment = label_match.group(1).strip()
        date_token_match = DATE_TOKEN_PATTERN.search(raw_segment)
        if not date_token_match:
            continue

        parsed = _parse_date_token(date_token_match.group(1))
        if parsed:
            return parsed

    return None


def _parse_date_token(raw_value: str) -> datetime | None:
    cleaned = re.sub(r'\s+', ' ', raw_value.strip().replace(',', ''))

    for date_format in DATE_FORMATS:
        try:
            parsed = datetime.strptime(cleaned, date_format)
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    return None
