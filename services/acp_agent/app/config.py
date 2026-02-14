from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class RuntimeMode(str, Enum):
    LOCAL_AUTONOMOUS = 'LOCAL_AUTONOMOUS'
    ACP = 'ACP'


@dataclass(frozen=True, slots=True)
class ModeResolution:
    effective_mode: RuntimeMode
    fallback_reason: str | None = None


class Settings(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    api_base_url: str = 'http://localhost:4000'
    user_ids: list[str] = Field(default_factory=list)
    interval_seconds: int = Field(default=86400, ge=1)
    request_timeout_seconds: float = Field(default=15.0, gt=0)
    max_retries: int = Field(default=3, ge=0)
    retry_backoff_seconds: float = Field(default=2.0, gt=0)

    acp_enabled: bool = True
    acp_env: Literal['sandbox', 'mainnet'] = 'sandbox'
    acp_agent_name: str = 'health-monitor-agent'
    acp_entity_id: int | None = None
    acp_private_key: str | None = None
    acp_wallet_address: str | None = None
    acp_keywords: list[str] = Field(default_factory=lambda: ['health', 'monitoring', 'diagnostics'])

    status_host: str = '0.0.0.0'
    status_port: int = Field(default=8010, ge=1, le=65535)
    log_level: str = 'INFO'

    @field_validator('api_base_url')
    @classmethod
    def validate_api_base_url(cls, value: str) -> str:
        if not value.startswith('http://') and not value.startswith('https://'):
            raise ValueError('api_base_url must start with http:// or https://')
        return value.rstrip('/')

    @field_validator('user_ids')
    @classmethod
    def validate_user_ids(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []

        for raw_value in values:
            normalized = str(UUID(raw_value))
            if normalized in seen:
                continue
            seen.add(normalized)
            deduped.append(normalized)

        return deduped

    @field_validator('acp_wallet_address')
    @classmethod
    def validate_wallet_address(cls, value: str | None) -> str | None:
        if value is None:
            return None

        if not value.startswith('0x') or len(value) != 42:
            raise ValueError('acp_wallet_address must start with 0x and be 42 characters long')

        return value

    @field_validator('acp_keywords')
    @classmethod
    def validate_keywords(cls, values: list[str]) -> list[str]:
        return [item for item in values if item]

    @property
    def has_acp_credentials(self) -> bool:
        return (
            self.acp_entity_id is not None
            and bool(self.acp_private_key)
            and bool(self.acp_wallet_address)
        )

    def resolve_mode(self, forced_mode: str | None) -> ModeResolution:
        if forced_mode == 'local':
            return ModeResolution(effective_mode=RuntimeMode.LOCAL_AUTONOMOUS)

        acp_requested = forced_mode == 'acp' or self.acp_enabled
        if acp_requested:
            if self.has_acp_credentials:
                return ModeResolution(effective_mode=RuntimeMode.ACP)

            return ModeResolution(
                effective_mode=RuntimeMode.LOCAL_AUTONOMOUS,
                fallback_reason=(
                    'ACP mode requested, but ACP credentials are incomplete '
                    '(need ACP_ENTITY_ID, ACP_PRIVATE_KEY, ACP_WALLET_ADDRESS). '
                    'Falling back to LOCAL_AUTONOMOUS mode.'
                ),
            )

        return ModeResolution(effective_mode=RuntimeMode.LOCAL_AUTONOMOUS)

    def selected_user_ids(self, override_user_id: str | None = None) -> list[str]:
        if override_user_id:
            return [str(UUID(override_user_id))]

        return list(self.user_ids)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> 'Settings':
        source = env or os.environ

        user_ids = _split_csv(source.get('USER_IDS', ''))
        keywords = _split_csv(source.get('ACP_KEYWORDS', 'health,monitoring,diagnostics'))
        acp_entity_id = _parse_optional_int(source.get('ACP_ENTITY_ID'))

        payload = {
            'api_base_url': source.get('API_BASE_URL', 'http://localhost:4000'),
            'user_ids': user_ids,
            'interval_seconds': source.get('INTERVAL_SECONDS', 86400),
            'request_timeout_seconds': source.get('REQUEST_TIMEOUT_SECONDS', 15),
            'max_retries': source.get('MAX_RETRIES', 3),
            'retry_backoff_seconds': source.get('RETRY_BACKOFF_SECONDS', 2),
            'acp_enabled': _parse_bool(source.get('ACP_ENABLED'), default=True),
            'acp_env': source.get('ACP_ENV', 'sandbox'),
            'acp_agent_name': source.get('ACP_AGENT_NAME', 'health-monitor-agent'),
            'acp_entity_id': acp_entity_id,
            'acp_private_key': source.get('ACP_PRIVATE_KEY') or None,
            'acp_wallet_address': source.get('ACP_WALLET_ADDRESS') or None,
            'acp_keywords': keywords,
            'status_host': source.get('STATUS_HOST', '0.0.0.0'),
            'status_port': source.get('STATUS_PORT', 8010),
            'log_level': source.get('LOG_LEVEL', 'INFO'),
        }

        try:
            return cls.model_validate(payload)
        except ValidationError as exc:
            raise ValueError(f'Invalid ACP agent configuration: {exc}') from exc


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(',') if item.strip()]


def _parse_optional_int(value: str | None) -> int | None:
    if value is None:
        return None

    stripped = value.strip()
    if stripped == '':
        return None

    return int(stripped)


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default

    return value.strip().lower() in {'1', 'true', 'yes', 'on'}
