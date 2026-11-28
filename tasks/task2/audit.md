# Аудит — Завдання 2

## Топ-3 зрізані кути / крайові випадки
| # | Що | Наслідок | Стан |
|---|---|---|---|
| 1 | Реєстрація спершу перевіряє email (`is_email_unique`), а потім вставляє рядок. Дві одночасні реєстрації з тим самим email обидві проходять перевірку. | Унікальний індекс відхиляє другий рядок, тож дані лишаються коректними, але клієнт отримує 500 замість 409. | Не виправлено. Відтворює `test_a_failed_statement_logs_no_values_and_the_500_carries_the_id`: тест детерміновано робить гонку й перевіряє, що в лог не потрапляє значення. |
| 2 | У checkout немає ключа ідемпотентності. | Клієнт, який повторить запит після таймауту, може створити друге замовлення, і склад буде зарезервовано двічі, доки замовлення не скасують. Тому повторів БД на сервері немає (`spec.md`, «Поза обсягом»). | Не виправлено, задокументовано. |
| 3 | Прототип у пам'яті працює в одному процесі. Замість блокувань рядків є один спільний write-lock, а унікальність email при одночасних запитах не гарантується. | Підходить лише для демонстрації сценаріїв, не для навантаження. Дані зникають після перезапуску. | Свідоме обмеження, [`adr/0010`](../../adr/0010-in-memory-prototype.md). |

<a id="n1"></a>
## N+1: виміряно, а не припущено
Метод: SQL-запити одного HTTP-запиту рахуються за рядками `db … -> rows=` логера `marketplace.db` при N = 1 і N = 10
(`tests/integration/test_sql_statement_counts.py`, `make test`).

| Запит | Запити до БД (однакові для 1 і 10) |
|---|---|
| `GET /orders/me` | `SELECT sessions`, `UPDATE sessions`, `SELECT orders,order_items` |
| `GET /orders/stats/statuses`, `…/daily-revenue` | `SELECT sessions`, `UPDATE sessions`, `SELECT seller_profiles`, `SELECT orders,order_items` |
| `GET /products/?category_id=` | `SELECT products` |
| `POST /orders/checkout` (1 / 10 рядків) | `SELECT sessions`, `UPDATE sessions`, `SELECT products`, `INSERT orders`, `UPDATE products`, `INSERT order_items` |
| `POST /orders/{id}/cancel` | `SELECT sessions`, `UPDATE sessions`, `SELECT orders`, `SELECT order_items` (selectinload), `UPDATE orders`, `SELECT products`, `UPDATE products` |

При 10 рядках `UPDATE products` і `INSERT order_items` — це один виклик драйвера (executemany, один round-trip),
хоча сервер оновлює кожен рядок окремо.

**Де N+1 виник і як виправлено** (коміт `b554477`; слід — [`ai/08`](../../ai/08-task2-business-process-logging.md),
розділ «What the AI did»).
- Перенесення категорії (`PATCH /categories/{id}`) читало предків окремим SELECT на кожен рівень дерева: 7 запитів
  на глибині 1 і 11 на глибині 5. Тепер `SQLCategoryRepository.ancestor_ids` виконує один рекурсивний CTE.
  `UNION` відкидає повторний id, тому навіть цикл, що вже є в даних, не зациклює обхід.
- Підрахунок також показав, що кожна команда записувала ковзний строк сесії двічі: в окремій транзакції і ще раз
  під час flush сесії запиту на commit. Тепер це один `UPDATE sessions` на запит
  (`test_the_sliding_session_expiry_is_written_once_per_request`).

## Поведінка на збоях
- **БД недоступна на старті.** Lifespan відкриває пул і виконує `SELECT now()`, пише рядок CRITICAL
  `database … is unreachable at startup`, і сервер завершується з кодом 3 ще до першого запиту
  (`test_startup_fails_fast_when_the_database_is_unreachable`; реальний запуск —
  [`docs/evidence/task2-log-startup-failure.txt`](../../docs/evidence/task2-log-startup-failure.txt), коміти `2a60d54`, `4c1caac`).
- **БД падає під час роботи.** Відповідь — 500 problem+json з `X-Business-Process-Id`. У лозі з'являються
  `db connection failed: …` і один рядок ERROR із типом винятку та SQL-операцією, без значень і без traceback
  (останні рядки [`docs/evidence/task2-log-sample.txt`](../../docs/evidence/task2-log-sample.txt);
  `test_a_request_without_a_database_is_one_logged_500_with_its_id`; коміт `2bc7624`).
- **БД перезапустили.** Застарілі з'єднання пулу замінюються (`pool_pre_ping`), тож перший запит після
  перезапуску не падає. Це перевіряє `make logs-demo`: запит «my orders (after a DB restart)» отримує 200, а в лозі
  видно `db connection failed: AdminShutdown` і новий SELECT. Тайм-аут з'єднання — 5 с.
- **Невідома помилка.** `UnexpectedErrorMiddleware` повертає один глобальний 500 і не перекидає виняток далі,
  тому uvicorn не друкує другий багаторядковий traceback із SQL.
