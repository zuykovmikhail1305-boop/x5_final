# Бронирование переговорок

Сотрудник может найти комнату по оборудованию, посмотреть свободное время и забронировать интервал от 15 минут до 8 часов. Бронь нужно подтвердить за 15 минут. Администратор создаёт комнаты и управляет их оснащением.

## Запуск

Нужны Docker с Compose v2 или новее и свободные порты 8000 и 9000. В корне проекта выполните одну команду.

```sh
docker compose up -d --build --wait
```

Откройте [Swagger UI](http://localhost:8000/docs) или [проверьте доступность API](http://localhost:8000/health). Все операции контракта доступны под префиксом `/api/v1`. Swagger отдаёт [исходный OpenAPI с расширением](openapi.yaml).

Одноразовый контейнер `init` создаёт случайный пароль PostgreSQL в отдельном томе. Успешный выход `init` с кодом 0 штатный. После готовности PostgreSQL и заглушки календаря контейнер `api` выполняет `alembic upgrade head` и запускает Uvicorn. Порт БД наружу не открыт. Для остановки с сохранением данных используйте `docker compose down`.

Миграция `002_demo_accounts` добавляет пользователей из [задания](ЗАДАНИЕ.md). В Swagger выполните `POST /auth/token` с логином и паролем, скопируйте значение `access_token` в **Authorize**. Срок действия токена составляет 12 часов. Демо-аккаунты предназначены только для локального стенда.

| Логин | Пароль для стенда | Права |
|---|---|---|
| alice | alice-secret | Сотрудник |
| bob | bob-secret | Сотрудник |
| admin | admin-secret | Администратор |

## Пример с curl

Команды рассчитаны на Bash с Python 3 и curl. Создадим комнату с проектором и забронируем её на ближайший будний день следующей недели по правилам заглушки.

```bash
api=http://localhost:8000/api/v1
field() { python -c "import json,sys; sys.stdout.write(str(json.load(sys.stdin)['$1']))"; }
token() {
  curl -fsS "$api/auth/token" -H 'Content-Type: application/json' \
    -d "{\"username\":\"$1\",\"password\":\"$1-secret\"}" | field access_token
}
admin=$(token admin)
alice=$(token alice)
room=$(curl -fsS "$api/resources" -H "Authorization: Bearer $admin" \
  -H 'Content-Type: application/json' -d '{"name":"North","capacity":6}' | field id)
curl -fsS "$api/resources/$room/equipment" -H "Authorization: Bearer $admin" \
  -H 'Content-Type: application/json' -d '{"kind":"projector"}'
curl -fsS "$api/equipment/projector/resources" -H "Authorization: Bearer $alice"

day=$(python -c 'from datetime import date,timedelta; d=date.today(); print(d+timedelta(days=7-d.weekday()), end="")')
key=$(python -c 'import uuid; print(uuid.uuid4(), end="")')
curl -fsS "$api/resources/$room/availability?date=$day" -H "Authorization: Bearer $alice"
booking=$(curl -fsS "$api/bookings" -H "Authorization: Bearer $alice" \
  -H "Idempotency-Key: $key" -H 'Content-Type: application/json' \
  -d "{\"resource_id\":$room,\"starts_at\":\"${day}T10:00:00+03:00\",\"ends_at\":\"${day}T11:00:00+03:00\"}" | field id)
curl -fsS -X POST "$api/bookings/$booking/confirm" -H "Authorization: Bearer $alice"
curl -fsS -X POST "$api/bookings/$booking/cancel" -H "Authorization: Bearer $alice"
```

Время начала должно быть кратно 15 минутам. Отправляйте дату и время с часовым поясом. Сервис проверяет рабочие дни по UTC+3. Список броней виден только владельцу, включая случаи, когда запрос делает администратор. Свободные интервалы отражают занятость за сутки, без проверки календаря.

## Оборудование

Тип `projector` означает проектор, `whiteboard` — маркерную доску, `video` — ВКС. Фильтр вынесен в отдельный маршрут, чтобы сохранить операции исходного контракта.

| Метод и путь | Действие |
|---|---|
| `GET /equipment/{kind}/resources` | Выбрать комнаты с оборудованием, доступны `is_active`, `limit` и `offset` |
| `GET /resources/{resource_id}/equipment` | Получить список оборудования |
| `POST /resources/{resource_id}/equipment` | Установить оборудование, например `{"kind":"video"}` |
| `GET /resources/{resource_id}/equipment/{kind}` | Проверить наличие конкретного типа |
| `DELETE /resources/{resource_id}/equipment/{kind}` | Снять оборудование |

Изменять оснащение может только администратор. Повторная установка, установка в неактивную комнату или снятие при текущей либо будущей активной брони возвращают 409. Отмена последней такой брони разрешает снятие.

## Устройство

```text
HTTP → src/routers/ → src/services/ → src/repositories/ → PostgreSQL
                           ↓
                     src/calendar.py → HTTP-календарь
```

- `src/main.py` управляет пулом БД, HTTP-клиентом и фоновой задачей. `src/handlers.py` преобразует ошибки в единый ответ.
- Сервисы задают границы транзакций. Для защиты от гонок используются блокировки строк пользователя и комнаты, а также ограничение `no_overlap` из `migrations/versions/001_core.py`.
- [Журнал решений](DECISIONS.md) описывает пограничные случаи, альтернативы и ограничения.

## Настройки

Локальный запуск работает без `.env`. Для переопределения значений скопируйте [.env.example](.env.example) в `.env` и снова запустите Compose.

| Переменная | Значение Compose | Назначение |
|---|---|---|
| `CALENDAR_BASE_URL` | `http://calendar:9000` | Базовый URL календаря. Для внешнего сервиса укажите `https://isdayoff.ru` |
| `CALENDAR_CACHE_SECONDS` | `5` | Срок кэша успешных ответов на тестовом стенде. Вне Compose по умолчанию 3600 секунд |
| `SWEEP_SECONDS` | `5` | Пауза между проверками просроченных броней |

При запуске вне Docker укажите `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` и адрес календаря. Нужна пустая PostgreSQL с правом установки `btree_gist`. После установки зависимостей выполните `alembic upgrade head`, затем `uvicorn src.main:app`. Локальную заглушку можно запустить через `uvicorn stub_calendar.main:app --port 9000`.

## Проверка

Используйте отдельный стенд со стандартной заглушкой, без активных броней демонстрационных пользователей. Тесты создают комнаты, сохраняют историю и переключают режим общего календаря. Запускайте их последовательно. Для проверок нужен Python 3.12. Вариант установки через uv без активации окружения приведён ниже.

```sh
uv venv --python 3.12
uv pip install -r requirements-dev.txt
uv run --no-project python -m pytest -q
uv run --no-project python -m pytest tests/acceptance/test_hard.py -v
uv run --no-project ruff check .
uv run --no-project ruff format --check .
docker compose exec api alembic check
```

В активированном окружении достаточно `python -m pytest`. Тесты используют `BASE_URL=http://localhost:8000/api/v1` и `CALENDAR_STUB_URL=http://localhost:9000`. При смене срока кэша передайте такое же значение `CALENDAR_CACHE_SECONDS` в окружение pytest.

Исходные файлы проверок сохранены. `tests/acceptance/conftest.py` связывает относительные импорты с общими фикстурами и перед проверкой сбоя ждёт истечения кэша. Корневой `conftest.py` после каждого теста отменяет через API только созданные им брони. Это позволяет повторять проверки на той же БД с реальным лимитом в пять броней. Внешний календарь в тестах не используется.
