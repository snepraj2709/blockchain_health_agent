# health-agent

Production-oriented monorepo for a health biomarker API.

## Structure

- `apps/api`: Fastify + TypeScript API with PostgreSQL persistence
- `packages/shared`: Shared Zod schemas and biomarker domain types
- `services/extractor`: Placeholder for extractor service
- `services/acp_agent`: Placeholder for ACP agent service

## Prerequisites

- Node.js 20+
- npm 10+
- Docker + Docker Compose

## Environment

```bash
cp .env.example .env
```

## Exact Commands

Start db:

```bash
docker compose up -d db
```

Install dependencies:

```bash
npm install
```

Run migrations:

```bash
npm run migrate:up
```

Start api:

```bash
npm run api:dev
```

Run tests:

```bash
npm test
```

Stop local stack:

```bash
docker compose down
```

## API Endpoints

- `POST /v1/reports/upload` (multipart: `userId`, `file` as PDF)
- `GET /v1/users/:userId/biomarkers?name=HbA1c`
- `GET /v1/users/:userId/alerts`
- `POST /v1/users/:userId/monitor/run`
