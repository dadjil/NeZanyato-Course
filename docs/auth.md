# Аутентификация и пользователи

Сервис `auth` владеет пользователями, паролями, ролями и сессиями. Другие сервисы проверяют access-токен локально и не обращаются к auth на каждый запрос.

## Роли

| Роль | Возможности |
| --- | --- |
| `student` | Регистрация, вход, просмотр расписания, бронирование |
| `teacher` | То же плюс управление дисциплинами и расписанием |
| `admin` | То же плюс управление пользователями и аудиториями |

Публичная регистрация создает только `student`. Пользователя с ролью `teacher` или `admin` создает администратор через `POST /api/auth/users`.

## Потоки

### Регистрация и вход

1. SPA вызывает `GET /api/auth/csrf` и получает cookie `nz_csrf`.
2. `POST /api/auth/register` или `POST /api/auth/login` принимает email и пароль.
3. Сервис возвращает публичные данные пользователя и устанавливает три cookie:
   - `nz_access` (httpOnly, path `/api`) с JWT на 15 минут;
   - `nz_refresh` (httpOnly, path `/api/auth`) с непрозрачным токеном на 30 дней;
   - `nz_csrf` (readable, path `/`) для double-submit проверки.
4. SPA отправляет `X-CSRF-Token` со значением `nz_csrf` во всех изменяющих запросах.

Пароль хешируется Argon2id через `pwdlib`. Skewing-защита от перебора пользователей: при неизвестном email проверяется фиктивный хеш.

### Обновление токена

`POST /api/auth/refresh` читает `nz_refresh`, проверяет CSRF и обновляет токены с ротацией. Старая запись помечается отозванной, новая создается в том же семействе сессий. Если отозванный токен использован повторно, отзывается все семейство. В базе хранится только SHA-256 хеш refresh-токена.

### Выход

`POST /api/auth/logout` отзывает текущую сессию. Параметр `all_devices=true` отзывает все сессии семейства. Cookie удаляются независимо от наличия токена.

## Защита

- Access-токен подписывается HS256, проверяет `iss`, `iat`, `exp` и тип `access`.
- Принимается токен из cookie `nz_access` или заголовка `Authorization: Bearer`.
- CSRF double-submit обязателен для `POST`, `PATCH`, `DELETE` в auth, кроме `register` и `login`.
- Ограничение частоты запросов через slowapi с storage в Redis: 5 регистраций, 10 входов и 30 обновлений в минуту с одного адреса.
- За заголовок `X-Forwarded-For` доверяют только запросы от ingress внутри кластера.
- Администратор не может понизить свою роль или отключить собственную учетную запись.
- Отключение учетной записи сразу блокирует вход. Уже выданный access-токен действует до истечения срока.

## События

Все изменения пользователей пишутся в outbox в той же транзакции и публикуются в `nezanyato.user.events.v1`: `user.registered`, `user.role_changed`, `user.activated`, `user.deactivated`.

## Основные endpoint-ы

| Метод | Путь | Описание |
| --- | --- | --- |
| GET | `/api/auth/csrf` | Выдать CSRF-токен |
| POST | `/api/auth/register` | Зарегистрировать студента |
| POST | `/api/auth/login` | Войти |
| POST | `/api/auth/refresh` | Обновить токены, ротация |
| POST | `/api/auth/logout` | Выйти |
| GET | `/api/auth/me` | Текущий пользователь |
| GET | `/api/auth/users` | Список пользователей, только admin |
| POST | `/api/auth/users` | Создать пользователя, только admin |
| GET | `/api/auth/users/{id}` | Пользователь по id, только admin |
| PATCH | `/api/auth/users/{id}` | Изменить роль или активность, только admin |

Полная спецификация доступна через Swagger UI: `http://localhost:8001/api/auth/docs`.

## Локальные команды

```powershell
uv run alembic -c apps/auth/alembic.ini upgrade head
uv run alembic -c apps/auth/alembic.ini check
uv run auth-seed
uv run uvicorn auth_service.main:app --port 8001
uv run pytest apps/auth/tests -q
```

`auth-seed` создает администратора из `SEED_ADMIN_EMAIL` и `SEED_ADMIN_PASSWORD`, если его еще нет. Миграции должны быть применены до запуска сида.
