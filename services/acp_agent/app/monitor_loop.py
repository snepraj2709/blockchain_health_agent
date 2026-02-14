from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

from app.config import RuntimeMode, Settings
from app.http_client import MonitorCallResult, MonitoringApiClient
from app.logging import log_event


class CycleSummary(BaseModel):
    model_config = ConfigDict(extra='forbid')

    cycle_start_utc: str
    cycle_duration_ms: int = Field(ge=0)
    users_total: int = Field(ge=0)
    users_succeeded: int = Field(ge=0)
    users_failed: int = Field(ge=0)
    total_alerts_created: int = Field(ge=0)


class MonitoringLoop:
    def __init__(
        self,
        settings: Settings,
        api_client: MonitoringApiClient,
        logger: logging.Logger,
        mode: RuntimeMode,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> None:
        self._settings = settings
        self._api_client = api_client
        self._logger = logger
        self._mode = mode
        self._sleep = sleep_fn or time.sleep

        self._last_cycle_summary: CycleSummary | None = None
        self._last_user_results: dict[str, dict[str, object]] = {}

    @property
    def mode(self) -> RuntimeMode:
        return self._mode

    def set_mode(self, mode: RuntimeMode) -> None:
        self._mode = mode

    def run_cycle(self, override_user_id: str | None = None) -> CycleSummary:
        cycle_started = time.monotonic()
        cycle_start_utc = datetime.now(timezone.utc).isoformat()

        user_ids = self._settings.selected_user_ids(override_user_id)
        if not user_ids:
            raise ValueError('No user IDs configured. Set USER_IDS or pass --user.')

        users_succeeded = 0
        users_failed = 0
        total_alerts_created = 0

        for user_id in user_ids:
            result = self._api_client.run_monitoring(user_id, mode=self._mode.value)
            self._last_user_results[user_id] = result.model_dump(mode='json')
            self._log_user_result(result)

            if result.success:
                users_succeeded += 1
                total_alerts_created += result.alerts_created or 0
            else:
                users_failed += 1

        summary = CycleSummary(
            cycle_start_utc=cycle_start_utc,
            cycle_duration_ms=int((time.monotonic() - cycle_started) * 1000),
            users_total=len(user_ids),
            users_succeeded=users_succeeded,
            users_failed=users_failed,
            total_alerts_created=total_alerts_created,
        )

        self._last_cycle_summary = summary
        self._log_cycle_summary(summary)

        return summary

    def run_forever(self, override_user_id: str | None = None) -> None:
        while True:
            self.run_cycle(override_user_id=override_user_id)
            self._sleep(self._settings.interval_seconds)

    def status_snapshot(self) -> dict[str, object]:
        return {
            'mode': self._mode.value,
            'lastCycleSummary': (
                self._last_cycle_summary.model_dump(mode='json')
                if self._last_cycle_summary is not None
                else None
            ),
            'lastUserResults': dict(self._last_user_results),
        }

    def _log_user_result(self, result: MonitorCallResult) -> None:
        payload = {
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            'mode': self._mode.value,
            'userId': result.user_id,
            'attempt': result.attempts,
            'status_code': result.status_code,
            'duration_ms': result.duration_ms,
        }

        if result.success:
            payload['result'] = {
                'evaluatedBiomarkers': result.evaluated_biomarkers,
                'alertsCreated': result.alerts_created,
                'alertsSkippedAsDuplicate': result.alerts_skipped_as_duplicate,
            }
            log_event(self._logger, logging.INFO, 'monitoring user run succeeded', **payload)
            return

        payload['error_type'] = result.error_type
        payload['error_message'] = result.error_message
        log_event(self._logger, logging.ERROR, 'monitoring user run failed', **payload)

    def _log_cycle_summary(self, summary: CycleSummary) -> None:
        log_event(
            self._logger,
            logging.INFO,
            'monitoring cycle completed',
            cycle_start_utc=summary.cycle_start_utc,
            cycle_duration_ms=summary.cycle_duration_ms,
            users_total=summary.users_total,
            users_succeeded=summary.users_succeeded,
            users_failed=summary.users_failed,
            total_alerts_created=summary.total_alerts_created,
        )
