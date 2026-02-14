from __future__ import annotations

import re
from typing import Final

from extractor.models import BiomarkerName


def _normalize_space(value: str) -> str:
    return re.sub(r'\s+', ' ', value).strip()


BIOMARKER_ALIASES: Final[dict[BiomarkerName, tuple[str, ...]]] = {
    BiomarkerName.HbA1c: (
        r'\bhba1c\b',
        r'\bhb\s*a1c\b',
        r'glycated\s+hemoglobin'
    ),
    BiomarkerName.LDL: (
        r'\bldl\s*-?c\b',
        r'\bldl\b',
        r'ldl\s+cholesterol'
    ),
    BiomarkerName.HDL: (
        r'\bhdl\s*-?c\b',
        r'\bhdl\b',
        r'hdl\s+cholesterol'
    ),
    BiomarkerName.Triglycerides: (
        r'\btriglycerides?\b',
        r'\btg\b'
    ),
    BiomarkerName.FastingGlucose: (
        r'\bfasting\s+blood\s+sugar\b',
        r'\bfbs\b',
        r'\bfasting\s+glucose\b',
        r'\bfasting\s+plasma\s+glucose\b'
    ),
    BiomarkerName.TSH: (
        r'\btsh\b',
        r'thyroid\s+stimulating\s+hormone'
    ),
    BiomarkerName.T3: (
        r'\bfree\s*t3\b',
        r'\btotal\s*t3\b',
        r'\bt3\b'
    ),
    BiomarkerName.T4: (
        r'\bfree\s*t4\b',
        r'\btotal\s*t4\b',
        r'\bt4\b'
    ),
    BiomarkerName.VitaminD: (
        r'\bvit(?:amin)?\s*d\b',
        r'25\s*\(?oh\)?\s*vit(?:amin)?\s*d',
        r'\b25\(oh\)d\b'
    ),
    BiomarkerName.VitaminB12: (
        r'\bvit(?:amin)?\s*b12\b',
        r'\bcobalamin\b'
    ),
    BiomarkerName.Creatinine: (
        r'\bcreatinine\b',
    ),
    BiomarkerName.ALT: (
        r'\bsgpt\b',
        r'\balt\b',
        r'alanine\s+aminotransferase'
    ),
    BiomarkerName.AST: (
        r'\bsgot\b',
        r'\bast\b',
        r'aspartate\s+aminotransferase'
    ),
    BiomarkerName.Hemoglobin: (
        r'\bhemoglobin\b',
        r'\bhaemoglobin\b',
        r'\bhb\b'
    ),
    BiomarkerName.WBC: (
        r'\bwbc\b',
        r'white\s+blood\s+cell\s+count',
        r'total\s+leucocyte\s+count'
    ),
    BiomarkerName.Platelet: (
        r'\bplatelet(?:s)?\b',
        r'platelet\s+count'
    )
}


DEFAULT_UNITS: Final[dict[BiomarkerName, str]] = {
    BiomarkerName.HbA1c: '%',
    BiomarkerName.LDL: 'mg/dL',
    BiomarkerName.HDL: 'mg/dL',
    BiomarkerName.Triglycerides: 'mg/dL',
    BiomarkerName.FastingGlucose: 'mg/dL',
    BiomarkerName.TSH: 'mIU/L',
    BiomarkerName.T3: 'ng/mL',
    BiomarkerName.T4: 'ng/dL',
    BiomarkerName.VitaminD: 'ng/mL',
    BiomarkerName.VitaminB12: 'pg/mL',
    BiomarkerName.Creatinine: 'mg/dL',
    BiomarkerName.ALT: 'U/L',
    BiomarkerName.AST: 'U/L',
    BiomarkerName.Hemoglobin: 'g/dL',
    BiomarkerName.WBC: '10^3/uL',
    BiomarkerName.Platelet: '10^3/uL'
}


UNIT_NORMALIZATION: Final[dict[str, str]] = {
    'mg/dl': 'mg/dL',
    'mgdl': 'mg/dL',
    'mmol/l': 'mmol/L',
    'mmoll': 'mmol/L',
    '%': '%',
    'miu/l': 'mIU/L',
    'uiu/ml': 'mIU/L',
    'mu/l': 'mIU/L',
    'ng/ml': 'ng/mL',
    'pg/ml': 'pg/mL',
    'u/l': 'U/L',
    'iu/l': 'U/L',
    'g/dl': 'g/dL',
    '10^3/ul': '10^3/uL',
    '10*3/ul': '10^3/uL',
    'lakhs/cumm': '10^3/uL'
}


UNIT_PATTERN = re.compile(
    r'(?i)(mg\s*/\s*d[li1]|mmol\s*/\s*l|m[iu]\s*/\s*l|u\s*/\s*l|iu\s*/\s*l|ng\s*/\s*ml|pg\s*/\s*ml|g\s*/\s*dl|%|10\^?3\s*/\s*u?l|lakhs\s*/\s*cumm)'
)

NUMERIC_PATTERN = re.compile(r'[-+]?\d+(?:,\d{3})*(?:\.\d+)?')
RANGE_PATTERN = re.compile(r'([-+]?\d+(?:\.\d+)?)\s*(?:-|–|to)\s*([-+]?\d+(?:\.\d+)?)', re.IGNORECASE)
UPPER_BOUND_PATTERN = re.compile(r'(?i)(?:<=|<)\s*([-+]?\d+(?:\.\d+)?)')
LOWER_BOUND_PATTERN = re.compile(r'(?i)(?:>=|>)\s*([-+]?\d+(?:\.\d+)?)')


def canonicalize_biomarker_name(raw_name: str) -> BiomarkerName | None:
    cleaned = _normalize_space(raw_name).lower()
    if not cleaned:
        return None

    normalized = re.sub(r'[^a-z0-9()%/+.-]+', ' ', cleaned)

    for biomarker, patterns in BIOMARKER_ALIASES.items():
        for pattern in patterns:
            if re.search(pattern, normalized, flags=re.IGNORECASE):
                return biomarker

    return None


def parse_float(raw_value: str) -> float | None:
    match = NUMERIC_PATTERN.search(raw_value.replace('−', '-'))
    if not match:
        return None

    numeric = match.group(0).replace(',', '')
    try:
        return float(numeric)
    except ValueError:
        return None


def extract_unit(raw_value: str) -> str | None:
    match = UNIT_PATTERN.search(raw_value)
    if not match:
        return None

    unit_key = re.sub(r'\s+', '', match.group(1)).lower()
    return UNIT_NORMALIZATION.get(unit_key, match.group(1).strip())


def normalize_unit(raw_unit: str | None, biomarker: BiomarkerName) -> str:
    if raw_unit:
        normalized_key = re.sub(r'\s+', '', raw_unit).lower()
        normalized = UNIT_NORMALIZATION.get(normalized_key)
        if normalized:
            return normalized
        return raw_unit.strip()

    return DEFAULT_UNITS[biomarker]


def parse_reference_range(raw_value: str) -> tuple[float | None, float | None]:
    cleaned = _normalize_space(raw_value)
    if not cleaned:
        return None, None

    range_match = RANGE_PATTERN.search(cleaned)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        if low <= high:
            return low, high
        return high, low

    upper_match = UPPER_BOUND_PATTERN.search(cleaned)
    if upper_match:
        return None, float(upper_match.group(1))

    lower_match = LOWER_BOUND_PATTERN.search(cleaned)
    if lower_match:
        return float(lower_match.group(1)), None

    return None, None
