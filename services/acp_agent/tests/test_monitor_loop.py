from __future__ import annotations

import logging

import httpx

from app.config import RuntimeMode, Settings
from app.http_client import MonitoringApiClient, RetryPolicy
from app.monitor_loop import MonitoringLoop


def _settings() -> Settings:
    return Settings(
        api_base_url='http://localhost:4000',
        user_ids=[
            '11111111-1111-1111-1111-111111111111',
            '22222222-2222-2222-2222-222222222222',
        ],
        interval_seconds=1,
        request_timeout_seconds=5,
        max_retries=0,
        retry_backoff_seconds=1,
        acp_enabled=False,
    )


def _logger() -> logging.Logger:
    logger = logging.getLogger('tests.monitor_loop')
    logger.handlers.clear()
    logger.addHandler(logging.NullHandler())
    logger.propagate = False
    return logger


def test_run_cycle_calls_monitor_endpoint_for_each_user() -> None:
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(
            status_code=200,
            json={
                'evaluatedBiomarkers': 2,
                'alertsCreated': 1,
                'alertsSkippedAsDuplicate': 0,
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler), timeout=5)
    api_client = MonitoringApiClient(
        base_url='http://localhost:4000',
        timeout_seconds=5,
        retry_policy=RetryPolicy(max_retries=0, backoff_seconds=1),
        http_client=http_client,
        sleep_fn=lambda _: None,
    )

    loop = MonitoringLoop(
        settings=_settings(),
        api_client=api_client,
        logger=_logger(),
        mode=RuntimeMode.LOCAL_AUTONOMOUS,
        sleep_fn=lambda _: None,
    )

    summary = loop.run_cycle()

    assert seen_urls == [
        'http://localhost:4000/v1/users/11111111-1111-1111-1111-111111111111/monitor/run',
        'http://localhost:4000/v1/users/22222222-2222-2222-2222-222222222222/monitor/run',
    ]
    assert summary.users_total == 2
    assert summary.users_succeeded == 2
    assert summary.users_failed == 0
    assert summary.total_alerts_created == 2


def test_run_cycle_summary_and_status_cache_with_partial_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith('/11111111-1111-1111-1111-111111111111/monitor/run'):
            return httpx.Response(
                status_code=200,
                json={
                    'evaluatedBiomarkers': 4,
                    'alertsCreated': 2,
                    'alertsSkippedAsDuplicate': 0,
                },
            )

        return httpx.Response(status_code=500, json={'message': 'temporary issue'})

    http_client = httpx.Client(transport=httpx.MockTransport(handler), timeout=5)
    api_client = MonitoringApiClient(
        base_url='http://localhost:4000',
        timeout_seconds=5,
        retry_policy=RetryPolicy(max_retries=0, backoff_seconds=1),
        http_client=http_client,
        sleep_fn=lambda _: None,
    )

    loop = MonitoringLoop(
        settings=_settings(),
        api_client=api_client,
        logger=_logger(),
        mode=RuntimeMode.LOCAL_AUTONOMOUS,
        sleep_fn=lambda _: None,
    )

    summary = loop.run_cycle()
    snapshot = loop.status_snapshot()

    assert summary.users_total == 2
    assert summary.users_succeeded == 1
    assert summary.users_failed == 1
    assert summary.total_alerts_created == 2

    last_cycle = snapshot['lastCycleSummary']
    assert isinstance(last_cycle, dict)
    assert last_cycle['users_total'] == 2

    last_results = snapshot['lastUserResults']
    assert isinstance(last_results, dict)
    assert last_results['11111111-1111-1111-1111-111111111111']['success'] is True
    assert last_results['22222222-2222-2222-2222-222222222222']['success'] is False


def test_user_override_runs_single_user() -> None:
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(
            status_code=200,
            json={
                'evaluatedBiomarkers': 1,
                'alertsCreated': 0,
                'alertsSkippedAsDuplicate': 0,
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler), timeout=5)
    api_client = MonitoringApiClient(
        base_url='http://localhost:4000',
        timeout_seconds=5,
        retry_policy=RetryPolicy(max_retries=0, backoff_seconds=1),
        http_client=http_client,
        sleep_fn=lambda _: None,
    )

    loop = MonitoringLoop(
        settings=_settings(),
        api_client=api_client,
        logger=_logger(),
        mode=RuntimeMode.LOCAL_AUTONOMOUS,
        sleep_fn=lambda _: None,
    )

    summary = loop.run_cycle(override_user_id='33333333-3333-3333-3333-333333333333')

    assert seen_urls == ['http://localhost:4000/v1/users/33333333-3333-3333-3333-333333333333/monitor/run']
    assert summary.users_total == 1
