# Процесс разработки

## Требования

- Docker 29 или новее с Docker Compose v2.
- uv 0.11 или новее.
- Git 2.40 или новее.
- Для этапа поставки: Terraform 1.9+, kind 0.27+, kubectl 1.30+.
- Python 3.12 устанавливается командой `uv python install 3.12`.

## Первичная настройка

```powershell
Copy-Item .env.example .env
uv sync
docker compose up -d
```

После старта доступны:

| Компонент | Адрес |
| --- | --- |
| PostgreSQL | localhost:5432 |
| Redis | localhost:6379 |
| Kafka | localhost:9092 |
| Mailpit UI | http://localhost:8025 |

Проверка состояния:

```powershell
docker compose ps
docker compose logs -f kafka
```

## Запуск сервисов

Сервисы запускаются из корня репозитория, чтобы настройки нашли `.env`.

| Сервис | Порт | Команда |
| --- | --- | --- |
| auth | 8001 | `uv run uvicorn auth_service.main:app --port 8001 --reload` |
| catalog | 8002 | `uv run uvicorn catalog_service.main:app --port 8002 --reload` |
| booking | 8003 | `uv run uvicorn booking_service.main:app --port 8003 --reload` |
| notification | 8004 | `uv run uvicorn notification_service.main:app --port 8004 --reload` |
| web | 5173 | `npm run dev --prefix apps/web` |

Документация OpenAPI доступна по пути `<префикс>/docs`, например `http://localhost:8002/api/catalog/docs`.

## Миграции и начальные данные

```powershell
uv run alembic -c apps/auth/alembic.ini upgrade head
uv run alembic -c apps/auth/alembic.ini check
uv run alembic -c apps/catalog/alembic.ini upgrade head
uv run alembic -c apps/catalog/alembic.ini check
uv run auth-seed
```

`auth-seed` создает администратора из `SEED_ADMIN_EMAIL` и `SEED_ADMIN_PASSWORD`. Команда идемпотентна и не меняет существующую запись. Миграции для booking и notification появятся вместе с моделями этих сервисов.

## Переменные окружения

Значения по умолчанию для локальной среды находятся в `.env.example`. Реальный `.env` не коммитится.

| Переменная | Назначение |
| --- | --- |
| ENVIRONMENT | local, test, staging или production |
| LOG_LEVEL | уровень логирования |
| POSTGRES_* | параметры администратора PostgreSQL для compose |
| `SERVICE_DB_NAME`, `SERVICE_DB_USER`, `SERVICE_DB_PASSWORD` | база и роль сервиса, где SERVICE это AUTH, CATALOG, BOOKING или NOTIFICATION |
| `SERVICE_DATABASE_URL` | строка подключения для локального запуска |
| DATABASE_URL | строка подключения внутри контейнера и кластера |
| REDIS_URL | общий Redis для кэша и ограничений |
| BOOKING_REDIS_URL, NOTIFICATION_REDIS_URL | отдельные логические базы Redis |
| KAFKA_BOOTSTRAP_SERVERS | адрес брокера |
| JWT_SECRET, JWT_ISSUER | подпись и издатель токенов |
| ACCESS_TOKEN_TTL_SECONDS, REFRESH_TOKEN_TTL_DAYS | время жизни токенов |
| COOKIE_DOMAIN, COOKIE_SECURE | область cookie и принудительный флаг Secure |
| RATE_LIMIT_ENABLED | включение ограничения частоты через Redis |
| SMTP_* | параметры отправки почты |
| WEB_ORIGIN, CORS_ORIGINS | разрешенные источники для SPA |
| SEED_ADMIN_EMAIL, SEED_ADMIN_PASSWORD | начальный администратор |

Сервисы читают `DATABASE_URL`, если он задан, иначе берут переменную с префиксом сервиса. Это позволяет использовать один `.env` локально и универсальные Secret в Kubernetes.

## Проверки

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run pytest
uv run pytest packages/common/tests/test_outbox.py -q
```

Покрытие:

```powershell
uv run pytest --cov --cov-report=term-missing
```

Pre-commit:

```powershell
uv sync
pre-commit install
pre-commit run --all-files
```

Хуки: Ruff, mypy, gitleaks, commitizen и базовые проверки файлов. Для gitleaks нужен установленный бинарник:

```powershell
winget install Gitleaks.Gitleaks
```

## GitFlow

- `main` содержит только релизы. Коммиты попадают туда через merge release или hotfix ветки.
- `develop` основная ветка разработки.
- `feature/<краткое-имя>` создается от `develop` и вливается обратно через merge commit.
- `release/<версия>` стабилизирует релиз, вливается в `main` и `develop`.
- `hotfix/<версия>` создается от `main`, вливается в `main` и `develop`.

Пример:

```powershell
git switch develop
git switch -c feature/booking-conflicts
git add .
git commit -m "feat(booking): add overlap validation"
git switch develop
git merge --no-ff feature/booking-conflicts
```

## Сообщения коммитов

Conventional Commits: `<type>(<scope>): <subject>`.

Типы: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert.

Примеры:

- `feat(auth): add refresh token rotation`
- `fix(booking): reject overlapping active bookings`
- `docs(adr): describe outbox delivery guarantees`
- `ci: add gitleaks secret scanning`

Проверка сообщения:

```powershell
uv run cz check --message "feat(api): add rooms endpoint"
```

## Непрерывная интеграция

`.github/workflows/ci.yml` запускает Ruff, mypy и pytest с покрытием. `.github/workflows/security.yml` выполняет gitleaks и pip-audit. Зависимости обновляются через Dependabot.

## Частые проблемы

- Изменения в init-скриптах PostgreSQL не применяются к существующему тому. Удалите том командой `docker compose down -v`.
- Kafka не проходит healthcheck при нехватке памяти. Выделите Docker не менее 6 ГБ.
- Порт занят другим процессом. Проверьте `Get-NetTCPConnection -LocalPort 5432`.
- Файлы, созданные в Windows, получили CRLF. Проверьте настройку `core.autocrlf` и `.gitattributes`.
- Сервис не видит переменные. Запускайте команды из корня репозитория и проверьте наличие `.env`.
