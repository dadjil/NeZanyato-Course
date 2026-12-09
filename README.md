# Не занято?

Информационная система управления расписанием и бронированием аудиторий. Сервис позволяет студентам и преподавателям находить свободные аудитории, бронировать слоты с проверкой конфликтов, отменять и переносить брони, а администраторам управлять аудиториями, дисциплинами и расписанием.

Проект выполняется как курсовая работа. Текущий статус: этап 3, сервис каталога аудиторий, дисциплин и расписания.

## Стек

| Слой | Технологии |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), asyncpg, Alembic |
| Аутентификация | Argon2id, JWT HS256, httpOnly cookie, CSRF double-submit, RBAC |
| Данные | PostgreSQL 17, Redis 7 |
| Обмен событиями | Apache Kafka 4 в режиме KRaft |
| Frontend | React, TypeScript, Vite, Mantine, TanStack Query |
| Фоновые задачи | Celery |
| Наблюдаемость | Prometheus, Grafana, structlog |
| Поставка | Docker, Kubernetes, Helm, Kustomize, ArgoCD, Terraform |
| Инструменты | uv, Ruff, mypy, pytest, pre-commit, gitleaks |

## Архитектура

```mermaid
flowchart LR
    browser[Браузер] --> ingress[Ingress]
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

Сервисы разделены по доменным границам и владеют собственными данными. Межсервисное взаимодействие строится на событиях Kafka, публикация выполняется через transactional outbox. Подробнее: [docs/architecture.md](docs/architecture.md).

## Структура репозитория

```text
apps/
  auth/            сервис аутентификации и пользователей
  catalog/         аудитории, дисциплины, расписание
  booking/         брони и проверка конфликтов
  notification/    письма, напоминания, iCal
  web/             SPA на React
packages/
  common/          общая библиотека: конфиг, БД, ошибки, Kafka, метрики
infra/
  docker/          вспомогательные образы и init-скрипты
  terraform/       локальный кластер, ArgoCD, платформенные сервисы
  k8s/             манифесты приложений и платформы
docs/
  adr/             архитектурные решения
.github/           CI, сканирование секретов, dependabot
compose.yaml       локальная инфраструктура
```

## Быстрый старт

Требования: Docker с Compose, uv 0.11 или новее. Python устанавливается через uv.

```powershell
Copy-Item .env.example .env
uv sync
docker compose up -d
uv run alembic -c apps/auth/alembic.ini upgrade head
uv run alembic -c apps/catalog/alembic.ini upgrade head
uv run auth-seed
uv run uvicorn auth_service.main:app --port 8001 --reload
uv run uvicorn catalog_service.main:app --port 8002 --reload
```

Проверка:

```powershell
curl http://localhost:8001/healthz
curl http://localhost:8001/readyz
start http://localhost:8001/api/auth/docs
start http://localhost:8002/api/catalog/docs
```

Остановка инфраструктуры:

```powershell
docker compose down
```

Удаление данных локальной инфраструктуры:

```powershell
docker compose down -v
```

## Разработка

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest
pre-commit run --all-files
```

Единый источник параметров и секретов: файл `.env` и переменные окружения. Шаблон находится в `.env.example`, реальный `.env` в репозиторий не попадает. Проверка утечек выполняется через gitleaks локально и в CI.

Ветвление: GitFlow. Основные ветки `main` и `develop`, рабочие ветки `feature/*`, `fix/*`, `release/*`, `hotfix/*`. Сообщения коммитов: Conventional Commits.

## Документация

- [Архитектура](docs/architecture.md)
- [Аутентификация и пользователи](docs/auth.md)
- [Каталог аудиторий и расписания](docs/catalog.md)
- [Процесс разработки](docs/development.md)
- [ADR 0001: границы сервисов](docs/adr/0001-service-boundaries.md)
- [ADR 0002: события и transactional outbox](docs/adr/0002-messaging-and-outbox.md)
- [ADR 0003: аутентификация и сессии](docs/adr/0003-auth-and-sessions.md)
- [ADR 0004: данные, состояние и резервное копирование](docs/adr/0004-data-and-backups.md)
- [ADR 0005: модель каталога и расписания](docs/adr/0005-catalog-and-schedule.md)
