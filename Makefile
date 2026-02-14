.PHONY: up down logs smoke

up:
	docker compose up --build

down:
	docker compose down -v

logs:
	docker compose logs -f api extractor acp_agent

smoke:
	./scripts/smoke_test.sh
