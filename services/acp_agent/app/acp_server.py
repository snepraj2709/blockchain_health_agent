from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, ValidationError

from app.config import Settings
from app.http_client import MonitoringApiClient
from app.logging import log_event


class RunMonitoringOperation(BaseModel):
    model_config = ConfigDict(extra='forbid')

    operation: Literal['run_monitoring']
    userId: UUID
    dryRun: bool = False


class ACPServer:
    def __init__(
        self,
        settings: Settings,
        api_client: MonitoringApiClient,
        logger: logging.Logger,
    ) -> None:
        self._settings = settings
        self._api_client = api_client
        self._logger = logger

        self._acp_client: Any = None
        self._acp_job_phase: Any = None
        self._acp_graduation_status: Any = None
        self._acp_online_status: Any = None

    @property
    def started(self) -> bool:
        return self._acp_client is not None

    def start(self) -> bool:
        if not self._settings.has_acp_credentials:
            log_event(
                self._logger,
                logging.WARNING,
                'ACP startup skipped due to missing credentials',
                mode='LOCAL_AUTONOMOUS',
            )
            return False

        try:
            from virtuals_acp.client import VirtualsACP
            from virtuals_acp.configs.configs import BASE_MAINNET_CONFIG_V2, BASE_SEPOLIA_CONFIG_V2
            from virtuals_acp.contract_clients.contract_client_v2 import ACPContractClientV2
            from virtuals_acp.models import ACPGraduationStatus, ACPJobPhase, ACPOnlineStatus
        except Exception as exc:  # noqa: BLE001
            log_event(
                self._logger,
                logging.ERROR,
                'ACP SDK import failed; falling back to LOCAL_AUTONOMOUS mode',
                error_type='acp_sdk_import_error',
                error_message=str(exc),
            )
            return False

        config = BASE_SEPOLIA_CONFIG_V2 if self._settings.acp_env == 'sandbox' else BASE_MAINNET_CONFIG_V2

        try:
            contract_client = ACPContractClientV2(
                agent_wallet_address=self._settings.acp_wallet_address,
                wallet_private_key=self._settings.acp_private_key,
                entity_id=self._settings.acp_entity_id,
                config=config,
            )

            self._acp_job_phase = ACPJobPhase
            self._acp_graduation_status = ACPGraduationStatus
            self._acp_online_status = ACPOnlineStatus
            self._acp_client = VirtualsACP(
                acp_contract_clients=contract_client,
                on_new_task=self._on_new_task,
            )

            log_event(
                self._logger,
                logging.INFO,
                'ACP server started',
                mode='ACP',
                acp_env=self._settings.acp_env,
                acp_agent_name=self._settings.acp_agent_name,
                keywords=self._settings.acp_keywords,
            )
            return True
        except Exception as exc:  # noqa: BLE001
            log_event(
                self._logger,
                logging.ERROR,
                'ACP startup failed; falling back to LOCAL_AUTONOMOUS mode',
                error_type='acp_startup_error',
                error_message=str(exc),
            )
            return False

    def prime_discoverability(self, user_id: str) -> dict[str, Any]:
        if not self._settings.has_acp_credentials:
            raise RuntimeError(
                'ACP credentials are required for priming '
                '(ACP_ENTITY_ID, ACP_PRIVATE_KEY, ACP_WALLET_ADDRESS).'
            )

        if not self.started and not self.start():
            raise RuntimeError('ACP client failed to initialize for priming.')

        if self._acp_client is None:
            raise RuntimeError('ACP client is unavailable.')

        keyword = (
            self._settings.acp_keywords[0]
            if self._settings.acp_keywords
            else 'health'
        )

        agents = self._acp_client.browse_agents(
            keyword=keyword,
            graduation_status=self._acp_graduation_status.ALL,
            online_status=self._acp_online_status.ALL,
            show_hidden_offerings=True,
            top_k=5,
        )

        candidate_agent = next((agent for agent in agents if getattr(agent, 'job_offerings', [])), None)
        if candidate_agent is None:
            raise RuntimeError(
                'ACP priming failed: no discoverable agents with job offerings were found for '
                f'keyword "{keyword}".'
            )

        offering = candidate_agent.job_offerings[0]
        service_requirement = {
            'operation': 'run_monitoring',
            'userId': user_id,
            'dryRun': True,
        }

        job_id = offering.initiate_job(
            service_requirement=service_requirement,
            evaluator_address=self._settings.acp_wallet_address,
            expired_at=datetime.now(tz=timezone.utc) + timedelta(minutes=4),
        )

        result = {
            'primed': True,
            'keyword': keyword,
            'jobId': job_id,
            'counterpartyWallet': candidate_agent.wallet_address,
            'counterpartyAgentId': candidate_agent.id,
            'operation': service_requirement,
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        }

        log_event(
            self._logger,
            logging.INFO,
            'ACP discoverability primed',
            **result,
        )

        return result

    def run_monitoring_operation(self, payload: dict[str, Any], mode_label: str = 'ACP') -> dict[str, Any]:
        operation = RunMonitoringOperation.model_validate(payload)
        user_id = str(operation.userId)

        endpoint = f'{self._settings.api_base_url}/v1/users/{user_id}/monitor/run'

        if operation.dryRun:
            return {
                'operation': operation.operation,
                'dryRun': True,
                'mode': mode_label,
                'request': {
                    'method': 'POST',
                    'url': endpoint,
                },
                'timestamp_utc': datetime.now(timezone.utc).isoformat(),
            }

        result = self._api_client.run_monitoring(user_id=user_id, mode=mode_label)
        if not result.success:
            raise RuntimeError(
                f'run_monitoring failed for user {user_id}: '
                f'{result.error_type or "unknown_error"} - {result.error_message or "unknown message"}'
            )

        return {
            'operation': operation.operation,
            'dryRun': False,
            'mode': mode_label,
            'userId': user_id,
            'statusCode': result.status_code,
            'attempts': result.attempts,
            'durationMs': result.duration_ms,
            'result': {
                'evaluatedBiomarkers': result.evaluated_biomarkers,
                'alertsCreated': result.alerts_created,
                'alertsSkippedAsDuplicate': result.alerts_skipped_as_duplicate,
            },
            'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        }

    def _parse_job_requirement(self, requirement: object) -> RunMonitoringOperation:
        if isinstance(requirement, str):
            try:
                payload = json.loads(requirement)
            except json.JSONDecodeError as exc:
                raise ValueError('Job requirement must be valid JSON when string-encoded.') from exc
        elif isinstance(requirement, dict):
            payload = requirement
        else:
            raise ValueError('Job requirement must be an object with operation,userId,dryRun.')

        try:
            return RunMonitoringOperation.model_validate(payload)
        except ValidationError as exc:
            raise ValueError(
                'Invalid run_monitoring payload. Expected '
                '{"operation":"run_monitoring","userId":"<uuid>","dryRun":false}.'
            ) from exc

    def _on_new_task(self, job: Any, memo_to_sign: Any | None = None) -> None:
        if self._acp_job_phase is None:
            return

        if memo_to_sign is None:
            return

        try:
            if (
                job.phase == self._acp_job_phase.REQUEST
                and memo_to_sign.next_phase == self._acp_job_phase.NEGOTIATION
            ):
                self._handle_request_phase(job)
                return

            if (
                job.phase == self._acp_job_phase.TRANSACTION
                and memo_to_sign.next_phase == self._acp_job_phase.EVALUATION
            ):
                self._handle_transaction_phase(job)
                return
        except Exception as exc:  # noqa: BLE001
            log_event(
                self._logger,
                logging.ERROR,
                'ACP task processing failed',
                error_type='acp_task_error',
                error_message=str(exc),
            )

    def _handle_request_phase(self, job: Any) -> None:
        try:
            operation = self._parse_job_requirement(job.requirement)
            job.accept('run_monitoring request accepted.')
            job.create_requirement(
                f'Accepted operation {operation.operation} for user {operation.userId}. '
                'Proceed to transaction phase to execute.'
            )

            log_event(
                self._logger,
                logging.INFO,
                'ACP request accepted',
                operation=operation.operation,
                userId=str(operation.userId),
            )
        except Exception as exc:  # noqa: BLE001
            reason = str(exc)
            job.reject(reason)
            log_event(
                self._logger,
                logging.WARNING,
                'ACP request rejected due to invalid payload',
                error_type='invalid_payload',
                error_message=reason,
            )

    def _handle_transaction_phase(self, job: Any) -> None:
        operation = self._parse_job_requirement(job.requirement)

        result = self.run_monitoring_operation(
            payload=operation.model_dump(mode='python'),
            mode_label='ACP',
        )

        job.deliver(json.dumps(result, ensure_ascii=True))
        log_event(
            self._logger,
            logging.INFO,
            'ACP transaction delivered run_monitoring result',
            operation=operation.operation,
            userId=str(operation.userId),
        )
