# Каталог аудиторий и расписания

Сервис `catalog` хранит аудитории, дисциплины и расписание занятий. Он отвечает за поиск подходящей аудитории по расписанию и публикует события об изменениях для сервиса бронирования. Текущий статус: этап 3.

## Модель данных

| Таблица | Назначение | Ключевые поля |
| --- | --- | --- |
| rooms | Аудитории | building, name, floor, capacity, equipment, is_active |
| disciplines | Дисциплины | code, title, description, is_active |
| schedule_entries | Занятия в расписании | room_id, discipline_id, group_name, teacher_name, start_at, end_at, version, is_active |
| outbox_messages | Неопубликованные события | topic, message_key, payload, published_at |

Аудитория уникальна в пределах корпуса по паре `building` и `name`. Код дисциплины уникален и приводится к верхнему регистру. Удаление реализовано как архивация через `is_active`, поэтому исторические записи сохраняются.

Расписание проверяет пересечение активных занятий в одной аудитории. Интервал задается как `[start_at, end_at)`, то есть занятие, заканчивающееся в 12:00, не конфликтует с занятием, начинающимся в 12:00. Каждое изменение увеличивает `version`, что позволяет потребителю событий игнорировать устаревшие версии.

Архивация аудитории отменяет будущие активные занятия этой аудитории и публикует события отмены. Архивация дисциплины с будущими активными занятиями запрещена.

## Роли и доступ

| Группа методов | student | teacher | admin |
| --- | --- | --- | --- |
| Чтение аудиторий, дисциплин и расписания | да | да | да |
| Поиск свободных аудиторий | да | да | да |
| Создание, изменение и архивация | нет | нет | да |

Все запросы требуют JWT в cookie `nz_access` или в заголовке `Authorization: Bearer`. Изменяющие запросы дополнительно требуют CSRF-заголовок `X-CSRF-Token`, совпадающий с cookie `nz_csrf`.

## API

Базовый префикс: `/api/catalog`. Полная спецификация доступна по адресу `http://localhost:8002/api/catalog/docs`.

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | `/rooms` | Список аудиторий с фильтрами building, min_capacity, include_inactive и пагинацией |
| GET | `/rooms/available` | Аудитории, свободные по расписанию в интервале start_at, end_at |
| POST | `/rooms` | Создание аудитории |
| GET | `/rooms/{room_id}` | Получение аудитории |
| PATCH | `/rooms/{room_id}` | Изменение аудитории, включая восстановление из архива |
| DELETE | `/rooms/{room_id}` | Архивация аудитории |
| GET | `/disciplines` | Список дисциплин с поиском query и пагинацией |
| POST | `/disciplines` | Создание дисциплины |
| GET | `/disciplines/{discipline_id}` | Получение дисциплины |
| PATCH | `/disciplines/{discipline_id}` | Изменение дисциплины |
| DELETE | `/disciplines/{discipline_id}` | Архивация дисциплины |
| GET | `/schedule` | Список занятий с фильтрами room_id, discipline_id, from_at, to_at |
| POST | `/schedule` | Создание занятия |
| PATCH | `/schedule/{entry_id}` | Изменение занятия |
| DELETE | `/schedule/{entry_id}` | Отмена занятия |

Ответы об ошибках используют формат `application/problem+json`. Основные коды: `room_not_found`, `discipline_not_found`, `schedule_entry_not_found`, `room_conflict`, `discipline_conflict`, `schedule_overlap`, `discipline_in_use`, `invalid_interval`, `forbidden`, `csrf_failed`.

Метод `/rooms/available` учитывает только расписание каталога. Финальная проверка пересечения с бронями выполняется в сервисе `booking`.

## События

Все события пишутся в `outbox_messages` в той же транзакции, что и изменение данных, и публикуются в топик `nezanyato.catalog.events.v1`.

| Тип события | Ключ | Payload |
| --- | --- | --- |
| room.created | room_id | Идентификатор, корпус, имя, этаж, вместимость, оборудование, is_active |
| room.updated | room_id | Актуальное состояние аудитории |
| room.archived | room_id | Состояние аудитории с is_active false |
| discipline.created | discipline_id | Идентификатор, код, название, описание, is_active |
| discipline.updated | discipline_id | Актуальное состояние дисциплины |
| discipline.archived | discipline_id | Состояние дисциплины с is_active false |
| schedule.published | room_id | entry_id, discipline_id, интервал, version, is_active, operation |

Поле `operation` принимает значения `created`, `updated` и `cancelled`. Пример события расписания:

```json
{
  "event_id": "0f0d0b0c-2c4f-4f0c-9e0e-2f7a9c0a6c11",
  "event_type": "schedule.published",
  "occurred_at": "2026-12-05T10:00:00Z",
  "producer": "catalog",
  "version": 1,
  "payload": {
    "entry_id": "6b6f0e73-6c1d-4f4c-9d3e-2f9f0b1e7a44",
    "room_id": "3f2a0b91-3b30-4f0a-9f5b-1c2d3e4f5a60",
    "discipline_id": "8d1c1a6e-1e2c-4f40-9b0a-4d5e6f708192",
    "group_name": "IU5-31B",
    "teacher_name": "Smith",
    "start_at": "2026-12-15T10:00:00+00:00",
    "end_at": "2026-12-15T12:00:00+00:00",
    "version": 2,
    "is_active": true,
    "operation": "updated"
  }
}
```

Потребитель должен хранить `event_id` и версию записи расписания. Повторная доставка не меняет состояние, а событие с меньшей версией игнорируется.

## Локальный запуск

```powershell
uv run alembic -c apps/catalog/alembic.ini upgrade head
uv run alembic -c apps/catalog/alembic.ini check
uv run uvicorn catalog_service.main:app --port 8002 --reload
uv run pytest apps/catalog -q
```

Перед запуском миграций поднимите инфраструктуру командой `docker compose up -d`.
