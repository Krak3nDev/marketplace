# spec — Завдання 2: прототип → БД, логер із business-process id

> **Намір — мої слова** (дослівно з `ai/08`, орфографію виправлено): «Сделай для задания 2 логгер с business-process
> id»; про прототип на статичних даних — «In-memory адаптер
> + честно».

Окремого абзацу наміру немає. Сценарії й критерії нижче взято з тексту Завдання 2 і з наявних сценаріїв `spec.md`
(Завдання 1), нових вимог не додано.

## Сценарії та очікувана поведінка
Сценарії ті самі, що в [`spec.md`](../../spec.md) (обліковий запис, магазин і товари, замовлення й оплата,
відвантаження, статистика). Кожен працює через HTTP API на двох сховищах, які обирає `MARKETPLACE_STORAGE`:
- `memory`: прототип на статичних даних без БД (`make run-memory`). Його додано **після** інтеграції з БД (це видно
  з історії комітів), а не перед нею. Рішення — [`adr/0010`](../../adr/0010-in-memory-prototype.md);
- `postgres` (за замовчуванням): PostgreSQL через SQLAlchemy. Вибір БД/ORM — [`adr/0001`](../../adr/0001-python-fastapi-sqlalchemy.md).

Кожен рядок логу запиту (застосунок, SQL із результатом, COMMIT/ROLLBACK, uvicorn, помилки) містить `[bp=<id>]`.
Той самий id повертається в `X-Business-Process-Id`; придатний вхідний uuid4 зберігається, інакше видається новий.
Як це влаштовано: [`adr/0008`](../../adr/0008-business-process-id-logging.md); як передаються залежності:
[`adr/0009`](../../adr/0009-dependency-management.md).

## Схема БД і запити
Таблиці, поля й CHECK-обмеження описано в [`docs/data-model.md`](../../docs/data-model.md). Запити кожного сценарію
видно в реальному лозі [`docs/evidence/task2-log-sample.txt`](../../docs/evidence/task2-log-sample.txt). Приклад для checkout:
`SELECT sessions` → `UPDATE sessions` (ковзний строк, окрема транзакція) → `SELECT products … FOR UPDATE` →
`INSERT orders` → `UPDATE products` → `INSERT order_items` → `COMMIT`. Читання виконує один запит `json_object` на
список (див. [аудит N+1](audit.md#n1)).

**Межі шарів.** Роути не містять ні SQL, ні транзакцій. Команди викликають `TransactionManager.commit()`: це порт, а
його SQL-реалізація лежить в `infrastructure`. SQL читання (`*Query`) свідомо розміщено в `application/<модуль>` ([`adr/0002`](../../adr/0002-cqrs-in-code.md),
[`adr/0004`](../../adr/0004-imperative-mapping-queries-in-application.md)): так прочитано вимогу «SQL і транзакції — лише в
репозиторіях/DAO». Межу перевіряють AST-правила 1–4 і 9.

## Сценарії помилок
| Збій | Поведінка |
|---|---|
| неможливе значення / очікувана відмова | 422 / 401 / 403 / 404 / 409 `application/problem+json` з `code` |
| БД недоступна на старті | старт зупиняється одразу: `SELECT now()` у lifespan, рядок CRITICAL, код виходу 3 |
| БД перезапущено | наступний запит проходить: `pool_pre_ping` замінює розірване з'єднання |
| БД падає під час запиту | 500 problem+json з `X-Business-Process-Id` і один рядок ERROR без значень і traceback |
| повторний вебхук оплати | 204, нічого не змінюється (`transaction_id` унікальний, рядок заблоковано) |
| відмовлений checkout | ROLLBACK: склад і замовлення не змінюються (в обох сховищах) |

## Критерії прийняття → тести
1. Усі основні сценарії працюють через HTTP без БД → `tests/integration/test_memory_storage.py`.
2. Кожен рядок запиту з налаштуваннями зі справжнього `logging.json` містить свій id, зокрема SQL, COMMIT/ROLLBACK і
   рядки uvicorn і багаторядковий traceback → `tests/integration/test_logging.py`, `tests/test_log_format.py`;
   реальний запуск uvicorn (зокрема перезапуск БД і старт без БД) → `make logs-demo`.
3. У лозі немає значень параметрів; 500 містить заголовок id → `test_a_failed_statement_logs_no_values_and_the_500_carries_the_id`,
   `test_bound_parameters_are_hidden_but_a_driver_message_can_repeat_a_value`.
4. Старт без БД падає одразу; запит без БД дає один залогований 500 → `tests/test_database_unreachable.py`.
5. Немає N+1: при 1 і 10 рядках запити однакові → `tests/integration/test_sql_statement_counts.py`.

## Поза обсягом (і чому)
- **Повтори транзакцій при збої БД.** Повтор після неоднозначного збою (COMMIT відправлено, з'єднання втрачено)
  може вдруге зарезервувати склад. Замість цього ідемпотентним є вебхук (його повторює провайдер), застарілі
  з'єднання замінює `pool_pre_ping`, а checkout повторює клієнт. Ключа ідемпотентності для checkout немає (див. аудит).
- **Збереження даних прототипу.** Прототип працює в одному процесі й не зберігає дані після перезапуску.
- **Службові рядки uvicorn поза запитом** («Started server process», «Shutting down») мають `bp=-`. Перевірка БД на
  старті має власний id, і кожен фізичний рядок запису, зокрема traceback, також його містить.

Аудит (топ-3 зрізані кути, N+1, поведінка на збоях): [`audit.md`](audit.md).
