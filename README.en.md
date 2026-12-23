[English](README.en.md) | [Русский](README.md)

# Ne Zanyato?

Information system for managing classroom schedules and bookings. Students and teachers can find available rooms, book time slots with conflict checks, cancel or reschedule bookings, while administrators manage rooms, disciplines and schedules.

The project is developed as a course project. Current stage: stage 3, classroom, discipline and schedule catalog service.

## Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), asyncpg, Alembic |
| Authentication | Argon2id, JWT HS256, httpOnly cookie, CSRF double-submit, RBAC |
| Data | PostgreSQL 17, Redis 7 |
| Event messaging | Apache Kafka 4 in KRaft mode |
| Frontend | React, TypeScript, Vite, Mantine, TanStack Query |
| Background tasks | Celery |
| Observability | Prometheus, Grafana, structlog |
| Delivery | Docker, Kubernetes, Helm, Kustomize, ArgoCD, Terraform |
| Tooling | uv, Ruff, mypy, pytest, pre-commit, gitleaks |

## Architecture

```mermaid
flowchart LR
    browser[Browser] --> ingress[Ingress]
    ingress --> web[web SPA]
    ingress --> auth[auth]
    ingress --> catalog[catalog]
    ingress --> booking[booking]
    ingress --> notification[notification]

    auth --> authdb[(PostgreSQL auth)]
    catalog --> catalogdb[(PostgreSQL catalog)]
    booking --> bookingdb[(PostgreSQL booking)]
    notification --> notificationdb[(PostgreSQL notification)]

    auth -. user events .-> kafka[(Kafka)]
    catalog -. catalog events .-> kafka
    booking -. booking events .-> kafka
    kafka -.-> notification
    kafka -.-> booking

    booking --> redis[(Redis)]
    notification --> redis
    notification --> smtp[SMTP / Mailpit]
```

Services are split along domain boundaries and own their data. Inter-service communication uses Kafka events with publishing through transactional outbox. Details: [docs/architecture.md](docs/architecture.md).

## Repository layout

```text
apps/
  auth/            authentication and users service
  catalog/         rooms, disciplines, schedules
  booking/         bookings and conflict checks
  notification/    emails, reminders, iCal
  web/             React SPA
packages/
  common/          shared library: config, DB, errors, Kafka, metrics
infra/
  docker/          auxiliary images and init scripts
  terraform/       local cluster, ArgoCD, platform services
  kind/            local kind cluster config (80/443 -> 30080/30443)
  k8s/             application and platform manifests
  k8s/scripts/     ready-to-use deploy, stop, start and port-forward scripts
docs/
  adr/             architecture decision records
.github/           CI, secret scanning, dependabot
compose.yaml       local stack: infrastructure, APIs and web app
```

## Quick start

Requirements: Docker with Compose, uv 0.11 or newer. Python is installed via uv.

```powershell
Copy-Item .env.example .env
docker compose up -d
```

Open http://localhost:5173 after startup. Compose starts PostgreSQL, Redis, Kafka, all four API services and the web application. Migrations run on service startup. The web app reaches the backend through the Vite proxy in the same Docker network.

API checks:

```powershell
curl http://localhost:8001/healthz
curl http://localhost:8001/readyz
start http://localhost:8001/api/auth/docs
start http://localhost:8002/api/catalog/docs
start http://localhost:8003/api/booking/docs
start http://localhost:8004/api/notifications/docs
```

Stop the infrastructure:

```powershell
docker compose down
```

Remove local infrastructure data:

```powershell
docker compose down -v
```

For a local Kubernetes deployment, use kind and the ready-to-use scripts in `infra/k8s/scripts`, see [docs/deployment.md](docs/deployment.md).

## Development

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest
pre-commit run --all-files
```

The single source of configuration and secrets is `.env` and environment variables. The template is `.env.example`; the real `.env` is not committed. Leak checks run with gitleaks locally and in CI.

Branching: GitFlow. Main branches are `main` and `develop`; working branches are `feature/*`, `fix/*`, `release/*`, `hotfix/*`. Commit messages follow Conventional Commits.

## Observability

Prometheus and Grafana are installed with the `kube-prometheus-stack` Helm chart. To access Grafana and the site in the local kind cluster, run:

```powershell
.\infra\k8s\scripts\port-forward.ps1
```

Then open `http://127.0.0.1:3000` (Grafana) and `http://nezanyato.local:8080` (site, with `127.0.0.1 nezanyato.local` in hosts).

Grafana credentials are stored in the `kube-prometheus-stack-grafana` secret (namespace `monitoring`); on Windows they can be read with `.\infra\k8s\scripts\get-grafana-creds.ps1`. The application admin from `.env` is unrelated to Grafana.

Working dashboard: [infra/grafana-dashboards/nezanyato-overview.json](infra/grafana-dashboards/nezanyato-overview.json). Automatic provisioning via ConfigMap is described in [docs/deployment.md](docs/deployment.md#наблюдаемость-prometheus--grafana).

## Documentation

- [Architecture](docs/architecture.md)
- [Authentication and users](docs/auth.md)
- [Classroom and schedule catalog](docs/catalog.md)
- [Development process](docs/development.md)
- [Kubernetes deployment](docs/deployment.md)
- [Grafana dashboard (NeZanyato Overview)](infra/grafana-dashboards/nezanyato-overview.json)
- [ADR 0001: service boundaries](docs/adr/0001-service-boundaries.md)
- [ADR 0002: events and transactional outbox](docs/adr/0002-messaging-and-outbox.md)
- [ADR 0003: authentication and sessions](docs/adr/0003-auth-and-sessions.md)
- [ADR 0004: data, state and backups](docs/adr/0004-data-and-backups.md)
- [ADR 0005: catalog and schedule model](docs/adr/0005-catalog-and-schedule.md)
