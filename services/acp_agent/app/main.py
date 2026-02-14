from __future__ import annotations

import argparse
import json
import logging
import threading
from typing import Callable

from app.acp_server import ACPServer
from app.config import RuntimeMode, Settings
from app.http_client import MonitoringApiClient, RetryPolicy
from app.logging import configure_logging, log_event
from app.monitor_loop import MonitoringLoop


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='ACP health monitoring agent runner')
    parser.add_argument('--once', action='store_true', help='Run one monitoring cycle and exit')
    parser.add_argument('--user', type=str, help='Run only for a specific user UUID')
    parser.add_argument('--mode', choices=['local', 'acp'], help='Force runtime mode')
    parser.add_argument(
        '--invoke-run-monitoring',
        action='store_true',
        help='Invoke ACP run_monitoring operation handler locally and exit',
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Use with --invoke-run-monitoring to skip monitor API call',
    )
    parser.add_argument(
        '--acp-prime',
        action='store_true',
        help='Run ACP discoverability priming flow and exit (requires ACP mode + credentials)',
    )
    return parser.parse_args()


def _start_status_server(
    loop: MonitoringLoop,
    mode_getter: Callable[[], RuntimeMode],
    settings: Settings,
    logger: logging.Logger,
) -> threading.Thread | None:
    try:
        from fastapi import FastAPI
        import uvicorn
    except Exception as exc:  # noqa: BLE001
        log_event(
            logger,
            logging.WARNING,
            'Status server disabled because FastAPI/Uvicorn are unavailable',
            error_type='status_server_import_error',
            error_message=str(exc),
        )
        return None

    app = FastAPI(title='health-agent-acp-runner', version='0.1.0')

    @app.get('/health')
    async def health() -> dict[str, str]:
        return {'status': 'ok'}

    @app.get('/status')
    async def status() -> dict[str, object]:
        snapshot = loop.status_snapshot()
        snapshot['mode'] = mode_getter().value
        return snapshot

    def run() -> None:
        uvicorn.run(app, host=settings.status_host, port=settings.status_port, log_level='warning')

    thread = threading.Thread(target=run, name='status-server', daemon=True)
    thread.start()

    log_event(
        logger,
        logging.INFO,
        'Status server started',
        host=settings.status_host,
        port=settings.status_port,
    )

    return thread


def main() -> int:
    args = parse_args()

    settings = Settings.from_env()
    logger = configure_logging(settings.log_level)

    resolution = settings.resolve_mode(args.mode)
    active_mode = resolution.effective_mode

    if resolution.fallback_reason:
        log_event(
            logger,
            logging.WARNING,
            resolution.fallback_reason,
            mode='LOCAL_AUTONOMOUS',
        )

    api_client = MonitoringApiClient(
        base_url=settings.api_base_url,
        timeout_seconds=settings.request_timeout_seconds,
        retry_policy=RetryPolicy(
            max_retries=settings.max_retries,
            backoff_seconds=settings.retry_backoff_seconds,
        ),
    )

    monitoring_loop = MonitoringLoop(
        settings=settings,
        api_client=api_client,
        logger=logger,
        mode=active_mode,
    )

    acp_server = ACPServer(settings=settings, api_client=api_client, logger=logger)

    if args.acp_prime:
        if active_mode != RuntimeMode.ACP:
            log_event(
                logger,
                logging.ERROR,
                'ACP priming requires ACP mode with valid credentials.',
                mode=active_mode.value,
            )
            api_client.close()
            return 1

        selected_users = settings.selected_user_ids(args.user)
        if not selected_users:
            log_event(
                logger,
                logging.ERROR,
                'ACP priming requires --user or USER_IDS in environment.',
            )
            api_client.close()
            return 1

        try:
            result = acp_server.prime_discoverability(selected_users[0])
            print(json.dumps(result, indent=2))
            api_client.close()
            return 0
        except Exception as exc:  # noqa: BLE001
            log_event(
                logger,
                logging.ERROR,
                'ACP priming failed',
                error_type='acp_prime_failed',
                error_message=str(exc),
            )
            api_client.close()
            return 1

    if args.invoke_run_monitoring:
        if not args.user:
            raise ValueError('--invoke-run-monitoring requires --user <uuid>')

        payload = {
            'operation': 'run_monitoring',
            'userId': args.user,
            'dryRun': args.dry_run,
        }

        result = acp_server.run_monitoring_operation(
            payload=payload,
            mode_label=active_mode.value,
        )
        print(json.dumps(result, indent=2))
        api_client.close()
        return 0

    _start_status_server(
        loop=monitoring_loop,
        mode_getter=lambda: active_mode,
        settings=settings,
        logger=logger,
    )

    if active_mode == RuntimeMode.ACP:
        started = acp_server.start()
        if not started:
            active_mode = RuntimeMode.LOCAL_AUTONOMOUS
            monitoring_loop.set_mode(active_mode)

    try:
        if args.once:
            monitoring_loop.run_cycle(override_user_id=args.user)
            return 0

        monitoring_loop.run_forever(override_user_id=args.user)
    finally:
        api_client.close()

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
