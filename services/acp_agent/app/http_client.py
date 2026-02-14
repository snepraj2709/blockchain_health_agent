from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx
from pydantic import BaseModel, ConfigDict, Field


class MonitorApiResponse(BaseModel):
    evaluatedBiomarkers: int = Field(ge=0)
    alertsCreated: int = Field(ge=0)
    alertsSkippedAsDuplicate: int = Field(ge=0)


class MonitorCallResult(BaseModel):
    model_config = ConfigDict(extra='forbid')

    user_id: str
    success: bool
    status_code: int | None
    attempts: int
    duration_ms: int
    evaluated_biomarkers: int | None = None
    alerts_created: int | None = None
    alerts_skipped_as_duplicate: int | None = None
    error_type: str | None = None
    error_message: str | None = None


@dataclass(slots=True)
class RetryPolicy:
    max_retries: int
    backoff_seconds: float


class MonitoringApiClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float,
        retry_policy: RetryPolicy,
        sleep_fn: Callable[[float], None] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip('/')
        self._timeout_seconds = timeout_seconds
        self._retry_policy = retry_policy
        self._sleep = sleep_fn or time.sleep
        self._http_client = http_client or httpx.Client(timeout=timeout_seconds)
        self._owns_client = http_client is None

    def close(self) -> None:
        if self._owns_client:
            self._http_client.close()

    def run_monitoring(self, user_id: str, mode: str) -> MonitorCallResult:
        endpoint = f'{self._base_url}/v1/users/{user_id}/monitor/run'
        started = time.monotonic()

        attempts = 0
        retried_after_429 = False

        while True:
            attempts += 1
            try:
                response = self._http_client.post(endpoint)
                status_code = response.status_code

                if 200 <= status_code < 300:
                    parsed = MonitorApiResponse.model_validate(response.json())
                    return MonitorCallResult(
                        user_id=user_id,
                        success=True,
                        status_code=status_code,
                        attempts=attempts,
                        duration_ms=_duration_ms(started),
                        evaluated_biomarkers=parsed.evaluatedBiomarkers,
                        alerts_created=parsed.alertsCreated,
                        alerts_skipped_as_duplicate=parsed.alertsSkippedAsDuplicate,
                    )

                if status_code == 429 and not retried_after_429:
                    retried_after_429 = True
                    self._sleep(self._retry_after_seconds(response, attempts))
                    continue

                if status_code >= 500 and attempts <= self._retry_policy.max_retries:
                    self._sleep(self._backoff_seconds(attempts))
                    continue

                return self._failure_result(
                    user_id=user_id,
                    status_code=status_code,
                    attempts=attempts,
                    started=started,
                    error_type='http_error',
                    error_message=_extract_error_message(response),
                )
            except httpx.RequestError as exc:
                if attempts <= self._retry_policy.max_retries:
                    self._sleep(self._backoff_seconds(attempts))
                    continue

                return self._failure_result(
                    user_id=user_id,
                    status_code=None,
                    attempts=attempts,
                    started=started,
                    error_type='network_error',
                    error_message=str(exc),
                )
            except ValueError as exc:
                return self._failure_result(
                    user_id=user_id,
                    status_code=200,
                    attempts=attempts,
                    started=started,
                    error_type='invalid_response',
                    error_message=str(exc),
                )

    def _retry_after_seconds(self, response: httpx.Response, attempts: int) -> float:
        retry_after = response.headers.get('Retry-After')
        if retry_after is not None:
            try:
                parsed = float(retry_after)
                if parsed > 0:
                    return parsed
            except ValueError:
                pass

        return self._backoff_seconds(attempts)

    def _backoff_seconds(self, attempts: int) -> float:
        exponent = max(attempts - 1, 0)
        return self._retry_policy.backoff_seconds * (2**exponent)

    @staticmethod
    def _failure_result(
        user_id: str,
        status_code: int | None,
        attempts: int,
        started: float,
        error_type: str,
        error_message: str,
    ) -> MonitorCallResult:
        return MonitorCallResult(
            user_id=user_id,
            success=False,
            status_code=status_code,
            attempts=attempts,
            duration_ms=_duration_ms(started),
            error_type=error_type,
            error_message=error_message,
        )


def _duration_ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload: Any = response.json()
        if isinstance(payload, dict):
            detail = payload.get('detail')
            message = payload.get('message')

            if isinstance(detail, dict):
                nested_message = detail.get('message')
                if isinstance(nested_message, str) and nested_message:
                    return nested_message
                return json.dumps(detail, ensure_ascii=True)

            if isinstance(detail, str) and detail:
                return detail

            if isinstance(message, str) and message:
                return message

            return json.dumps(payload, ensure_ascii=True)
    except ValueError:
        pass

    text = response.text.strip()
    if text:
        return text

    return f'HTTP {response.status_code}'
