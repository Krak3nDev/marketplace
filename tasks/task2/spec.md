# spec — Завдання 2: прототип → БД, логер із business-process id

## Намір
Коротко, що я сказав AI (зведено AI з моїх повідомлень; дослівно — [`ai/08`](../../ai/08-task2-business-process-logging.md),
тут орфографію виправлено):
- **Логер із business-process id**, зроблений так, як це ідіоматично роблять у Python: «Разве не через middleware
  FastAPI?» → «Давай asgi-correlation-id.»
- **Прототип на статичних даних**: у моїй історії його не було, тому — «In-memory адаптер + честно». Додаю його після
  БД і прямо про це пишу.
- **Що для мене тут головне**: правильно логувати дані; один глобальний обробник помилок замість try/except на все
  тіло кожної функції; правильно вбудовувати архітектуру й декомпозувати модулі.
- Решта — текст Завдання 2:  Сценарії й критерії нижче взято з нього і зі
  сценаріїв [`spec.md`](../../spec.md) Завдання 1; нових вимог не додано.

## Сценарії
Сценарії Завдання 1 (обліковий запис, магазин і товари, замовлення й оплата, відвантаження, статистика) працюють через
HTTP API на двох сховищах, які обирає `MARKETPLACE_STORAGE`:
- `memory`: прототип на статичних даних без БД (`make run-memory`). Його додано **після** БД ([ADR 0010](../../adr/0010-in-memory-prototype.md));
- `postgres`: PostgreSQL ([ADR 0016](../../adr/0016-database-postgresql.md)).

Логер і id — [ADR 0008](../../adr/0008-business-process-id-logging.md), залежності —
[ADR 0009](../../adr/0009-dependency-management.md), межі шарів — [ADR 0017](../../adr/0017-sql-in-query-modules.md),
схема — [`docs/data-model.md`](../../docs/data-model.md), запити кожного сценарію — реальний лог
[`docs/evidence/task2-log-sample.txt`](../../docs/evidence/task2-log-sample.txt), збої й N+1 — [аудит](audit.md).

## Критерії прийняття → тести
1. Усі основні сценарії працюють через HTTP без БД → `tests/integration/test_memory_storage.py`.
2. Кожен рядок запиту (застосунок, SQL із результатом, COMMIT/ROLLBACK, uvicorn, traceback) містить id цього запиту.
   Рядка `bp=-` немає, навіть якщо вхідний id непридатний → `tests/integration/test_logging.py`,
   `tests/test_business_process_lines.py`, `tests/test_log_format.py`; на справжньому uvicorn → `make logs-demo`.
3. У лозі немає значень параметрів, а відповідь 500 містить заголовок з id →
   `test_a_failed_statement_logs_no_values_and_the_500_carries_the_id`.
4. Паралельні запити з тим самим унікальним ключем (email, магазин користувача, transaction id) дають один успіх, а
   решта отримує 409; жодного 500 → `tests/integration/test_unique_races.py`.
5. Без БД старт зупиняється одразу (код 3). Якщо БД недоступна під час роботи, відповідь — 503
   `INFRA_DATABASE_UNAVAILABLE` з id і одним рядком логу без значень → `tests/test_database_unreachable.py`,
   `tests/integration/test_database_outage.py`.
6. Немає N+1: при 1 і 10 рядках кількість запитів однакова → `tests/integration/test_sql_statement_counts.py`.
7. `make run` і `make run-memory` стартують і відповідають → `tests/test_run_targets.py` (запускає `make run-memory`
   і перевіряє `logging.json` після `import marketplace` — причину збою `make run`); `make run` перевірено вручну.
8. Роути, домен і `common` не імпортують SQLAlchemy чи psycopg. SQL є лише в `infrastructure/` і в `*Query` →
   AST-правила 1–4, 9, 10 (`make arch`).

## Поза обсягом (і чому)
- Повтори транзакцій на сервері і ключ ідемпотентності для checkout: повтор може вдруге зарезервувати склад
  ([аудит](audit.md), кут 2).
- Збереження даних прототипу після перезапуску.
- Рядки поза запитом мають `bp=-`: службові рядки uvicorn про старт і зупинку і `asyncio` «Using selector» (повний
  перелік — [аудит](audit.md#bp)). Перевірка БД на старті та закриття на зупинці мають кожна свій id.
