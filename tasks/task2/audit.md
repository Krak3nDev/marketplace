# Аудит — Завдання 2

## Топ-3 зрізані кути / крайові випадки
| # | Що | Наслідок | Стан |
|---|---|---|---|
| 1 | Реєстрація, відкриття магазину й вебхук оплати спершу перевіряють (email вільний? магазину ще немає? transaction id не використано?), а потім пишуть. Два одночасні запити обидва проходять перевірку. | Унікальне обмеження відхиляло другий запис. Дані лишалися коректними, але клієнт отримував 500: з 6 паралельних реєстрацій одного email вийшло `[201, 409×4, 500]`. | Виправлено в `9c92b5a`. SQLSTATE 23505 стає `UniqueViolation`, після чого транзакцію відкочено, а команда повертає свій результат (`EmailTaken`, `AlreadyASeller`, `TransactionUsedElsewhere`) → 409. Прототип у пам'яті перевіряє ті самі ключі на commit. Тест: `tests/integration/test_unique_races.py`, де бар'єр після перевірки робить гонку гарантованою. Знайдено незалежним рев'ю ([`ai/08`](../../ai/08-task2-business-process-logging.md), розділ «Third review»). |
| 2 | У checkout немає ключа ідемпотентності. | Клієнт, який повторить запит після таймауту, може створити друге замовлення, і склад буде зарезервовано двічі, доки замовлення не скасують. Тому сервер не повторює транзакції: повтор після неоднозначного збою (COMMIT відправлено, з'єднання втрачено) мав би той самий наслідок. | Не виправлено, задокументовано. Ідемпотентним є вебхук, бо його повторює провайдер. |
| 3 | Прототип у пам'яті працює в одному процесі. Замість блокувань рядків є один спільний write-lock. | Підходить лише для демонстрації сценаріїв, не для навантаження. Дані зникають після перезапуску. | Свідоме обмеження, [`adr/0010`](../../adr/0010-in-memory-prototype.md). |

<a id="n1"></a>
## N+1: виміряно, а не припущено
Метод: SQL-запити одного HTTP-запиту рахуються за рядками `db … -> rows=` логера `marketplace.db` при N = 1 і N = 10
(`tests/integration/test_sql_statement_counts.py`, `make test`).

| Запит | Запити до БД (однакові для 1 і 10) |
|---|---|
| `GET /orders/me` | `SELECT sessions`, `UPDATE sessions`, `SELECT orders,order_items` |
| `GET /orders/stats/statuses`, `…/daily-revenue` | `SELECT sessions`, `UPDATE sessions`, `SELECT seller_profiles`, `SELECT orders,order_items` |
| `GET /products/?category_id=` | `SELECT products` |
| `POST /orders/checkout` (1 / 10 рядків) | `SELECT sessions`, `UPDATE sessions`, `SELECT products` (`FOR UPDATE`), `INSERT orders`, `UPDATE products`, `INSERT order_items` |
| `POST /orders/{id}/cancel` | `SELECT sessions`, `UPDATE sessions`, `SELECT orders`, `SELECT order_items` (selectinload), `UPDATE orders`, `SELECT products`, `UPDATE products` |

При 10 рядках `UPDATE products` і `INSERT order_items` — це один виклик драйвера (executemany, один round-trip),
хоча сервер оновлює кожен рядок окремо. Кожне читання списку — один запит `json_build_object` / `json_agg`
(`application/common/json_shape.py`).

**Де N+1 виник і як виправлено** (коміт `b554477`; слід — [`ai/08`](../../ai/08-task2-business-process-logging.md),
розділ «What the AI did»).
- Перенесення категорії (`PATCH /categories/{id}`) читало предків окремим SELECT на кожен рівень дерева: 7 запитів
  на глибині 1 і 11 на глибині 5. Тепер `SQLCategoryRepository.ancestor_ids` виконує один рекурсивний CTE.
  `UNION` відкидає повторний id, тому навіть цикл, що вже є в даних, не зациклює обхід.
- Підрахунок також показав, що кожна команда записувала ковзний строк сесії двічі: в окремій транзакції і ще раз
  під час flush сесії запиту на commit. Тепер це один `UPDATE sessions` на запит
  (`test_the_sliding_session_expiry_is_written_once_per_request`).

## Поведінка на збоях
| Збій | Поведінка | Доказ |
|---|---|---|
| неможливе значення / очікувана відмова | 422 / 401 / 403 / 404 / 409 `application/problem+json` з `code` | `tests/integration/test_api.py` |
| БД недоступна на старті | Lifespan відкриває пул і виконує `SELECT now()`. Пише рядок CRITICAL `database … is unreachable at startup`, і сервер завершується з кодом 3 ще до першого запиту. | `test_startup_fails_fast_when_the_database_is_unreachable`; [`task2-log-startup-failure.txt`](../../docs/evidence/task2-log-startup-failure.txt) |
| БД недоступна під час роботи (з'єднання відхилено чи розірвано, сервер зупиняється, пул вичерпано) | 503 problem+json `INFRA_DATABASE_UNAVAILABLE` з `X-Business-Process-Id`. У лозі `db connection failed: …` і один рядок ERROR `database unavailable on …` з типами винятків, без значень і traceback (`856ecba`). | `tests/integration/test_database_outage.py` (БД зупинено посеред роботи), `test_a_request_without_a_database_is_one_logged_503_with_its_id`; останні рядки [`task2-log-sample.txt`](../../docs/evidence/task2-log-sample.txt) |
| БД перезапустили | Застарілі з'єднання пулу замінюються (`pool_pre_ping`), тож перший запит після перезапуску не падає. Тайм-аут з'єднання — 5 с. | `make logs-demo`: «my orders (after a DB restart)» → 200, у лозі `db connection failed: AdminShutdown` і новий SELECT |
| гонка за унікальний ключ | 409 тієї ж команди, не 500 (кут 1) | `tests/integration/test_unique_races.py` |
| повторний вебхук оплати | 204, нічого не змінюється: рядок замовлення заблоковано, `transaction_id` унікальний | `test_webhook_is_idempotent_per_transaction`, `make logs-demo` («webhook repeated») |
| відмовлений checkout | ROLLBACK: склад і замовлення не змінюються (в обох сховищах) | `test_checkout_reserves_stock_and_rejects_more_than_left`, `test_a_failed_command_leaves_nothing_behind` (пам'ять) |
| БД відхилила інструкцію (помилка коду) | Один глобальний 500 `INFRA_SERVER_UNEXPECTED` (`UnexpectedErrorMiddleware`). Виняток не перекидається далі, тож uvicorn не друкує другий traceback із SQL. | `test_a_failed_statement_logs_no_values_and_the_500_carries_the_id` |

<a id="bp"></a>
## Рядки без business-process id
`bp=-` мають лише рядки поза запитом: `asyncio` «Using selector» та uvicorn «Started server process», «Waiting for
application startup», «Application startup complete», «Uvicorn running on», «Shutting down», «Waiting for application
shutdown», «Application shutdown complete», «Finished server process». Попередження `asgi_correlation_id` про
непридатний вхідний id виводилося до того, як id було встановлено. Тепер цей логер має рівень ERROR (`d71277e`). Новий
id видно в рядку доступу й у заголовку. `make logs-demo` завершується з помилкою, якщо між «Uvicorn running on» і
«Shutting down» трапляється `bp=-`.
