from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class BiomarkerName(str, Enum):
    HbA1c = 'HbA1c'
    LDL = 'LDL'
    HDL = 'HDL'
    Triglycerides = 'Triglycerides'
    FastingGlucose = 'FastingGlucose'
    TSH = 'TSH'
    T3 = 'T3'
    T4 = 'T4'
    VitaminD = 'VitaminD'
    VitaminB12 = 'VitaminB12'
    Creatinine = 'Creatinine'
    ALT = 'ALT'
    AST = 'AST'
    Hemoglobin = 'Hemoglobin'
    WBC = 'WBC'
    Platelet = 'Platelet'


class NormalizedBiomarker(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: BiomarkerName
    value: float
    unit: str = Field(min_length=1)
    observedAt: datetime
    referenceLow: float | None = None
    referenceHigh: float | None = None

    @field_validator('observedAt')
    @classmethod
    def ensure_observed_at_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @field_validator('unit')
    @classmethod
    def ensure_unit_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('unit must be non-empty')
        return cleaned

    @field_serializer('observedAt')
    def serialize_observed_at(self, value: datetime) -> str:
        value_utc = value.astimezone(timezone.utc)
        return value_utc.isoformat(timespec='milliseconds').replace('+00:00', 'Z')


class ExtractMeta(BaseModel):
    model_config = ConfigDict(extra='forbid')

    parser: Literal['deterministic', 'llm_fallback']
    pages: int = Field(ge=1)
    confidence: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class ExtractResponse(BaseModel):
    model_config = ConfigDict(extra='forbid')

    biomarkers: list[NormalizedBiomarker] = Field(min_length=1)
    meta: ExtractMeta
