from __future__ import annotations

from collections.abc import Callable

import httpx

from app.http_client import MonitoringApiClient, RetryPolicy


def _build_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    max_retries: int = 3,
    backoff_seconds: float = 2.0,
    sleep_calls: list[float] | None = None,
) -> MonitoringApiClient:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport, timeout=15)

    calls = sleep_calls if sleep_calls is not None else []

    return MonitoringApiClient(
        base_url='http://localhost:4000',
        timeout_seconds=15,
        retry_policy=RetryPolicy(max_retries=max_retries, backoff_seconds=backoff_seconds),
        sleep_fn=lambda seconds: calls.append(seconds),
        http_client=http_client,
    )


def test_run_monitoring_success_without_retry() -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(
            status_code=200,
            json={
                'evaluatedBiomarkers': 3,
                'alertsCreated': 2,
                'alertsSkippedAsDuplicate': 1,
            },
        )

    client = _build_client(handler)
    result = client.run_monitoring('11111111-1111-1111-1111-111111111111', mode='LOCAL_AUTONOMOUS')

    assert requests == ['http://localhost:4000/v1/users/11111111-1111-1111-1111-111111111111/monitor/run']
    assert result.success is True
    assert result.attempts == 1
    assert result.status_code == 200
    assert result.evaluated_biomarkers == 3
    assert result.alerts_created == 2
    assert result.alerts_skipped_as_duplicate == 1


def test_run_monitoring_retries_500_with_exponential_backoff() -> None:
    responses = iter(
        [
            httpx.Response(status_code=500, json={'message': 'temporary error'}),
            httpx.Response(status_code=500, json={'message': 'still failing'}),
            httpx.Response(
                status_code=200,
                json={
                    'evaluatedBiomarkers': 1,
                    'alertsCreated': 0,
                    'alertsSkippedAsDuplicate': 0,
                },
            ),
        ]
    )

    sleep_calls: list[float] = []

    def handler(_: httpx.Request) -> httpx.Response:
        return next(responses)

    client = _build_client(handler, max_retries=3, backoff_seconds=2, sleep_calls=sleep_calls)
    result = client.run_monitoring('11111111-1111-1111-1111-111111111111', mode='LOCAL_AUTONOMOUS')

    assert result.success is True
    assert result.attempts == 3
    assert sleep_calls == [2.0, 4.0]


def test_run_monitoring_retries_network_error() -> None:
    attempts = {'count': 0}
    sleep_calls: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts['count'] += 1
        if attempts['count'] == 1:
            raise httpx.ConnectError('connection dropped', request=request)

        return httpx.Response(
            status_code=200,
            json={
                'evaluatedBiomarkers': 5,
                'alertsCreated': 1,
                'alertsSkippedAsDuplicate': 0,
            },
        )

    client = _build_client(handler, max_retries=2, backoff_seconds=1.5, sleep_calls=sleep_calls)
    result = client.run_monitoring('11111111-1111-1111-1111-111111111111', mode='LOCAL_AUTONOMOUS')

    assert result.success is True
    assert result.attempts == 2
    assert sleep_calls == [1.5]


def test_run_monitoring_retries_rate_limit_once() -> None:
    responses = iter(
        [
            httpx.Response(status_code=429, headers={'Retry-After': '1'}),
            httpx.Response(
                status_code=200,
                json={
                    'evaluatedBiomarkers': 2,
                    'alertsCreated': 1,
                    'alertsSkippedAsDuplicate': 0,
                },
            ),
        ]
    )

    sleep_calls: list[float] = []

    def handler(_: httpx.Request) -> httpx.Response:
        return next(responses)

    client = _build_client(handler, max_retries=0, backoff_seconds=3, sleep_calls=sleep_calls)
    result = client.run_monitoring('11111111-1111-1111-1111-111111111111', mode='LOCAL_AUTONOMOUS')

    assert result.success is True
    assert result.attempts == 2
    assert sleep_calls == [1.0]
