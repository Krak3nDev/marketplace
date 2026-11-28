# Marketplace API

HTTP API маркетплейсу з багатьма продавцями: будь-який користувач купує і може відкрити власний магазин; ціни — лише
з каталогу, оплату підтверджує лише платіжний провайдер. Задум, сценарії й межі — [`spec.md`](spec.md).

Курсовий проєкт РПЗнП. Співавторство: магазини, товари й категорії спершу написав Pavlo Makarenko (історія збережена
з його авторством, ліцензія MIT — [`LICENSE`](LICENSE)); решта і переробка — моя, з AI (слід — [`ai/`](ai/)).

## Стек
Python 3.12, FastAPI, SQLAlchemy 2 (імперативний мапінг на доменні dataclass), Alembic, dishka, PostgreSQL;
uv, ruff, strict mypy (без явного `Any`), lefthook.

## Запуск
```bash
uv sync
make hooks                 # git-хуки lefthook: формат, лінт, mypy, AST-правила, smoke-тест, збірка
cp env.dist .env           # POSTGRES_*, PAYMENT_WEBHOOK_SECRET
make db-up                 # PostgreSQL на 127.0.0.1:55432 (POSTGRES_HOST_PORT), не 5432-5434
set -a; . ./.env; set +a   # make run читає лише змінні середовища, не .env
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55432   # API поза Docker; у compose — database:5432
uv run alembic upgrade head
make run                   # uvicorn з --log-config logging.json (PORT=8000 за замовчуванням): кожен рядок з [bp=<id>]
```
Прототип на статичних даних, без БД (Завдання 2): `make run-memory` (`MARKETPLACE_STORAGE=memory`); вхід —
`buyer@example.com` / `seller@example.com`, пароль `supersecret` (`infrastructure/memory/seed.py`).
Реальний лог сервера з business-process id: `make logs-demo` → `docs/evidence/task2-log-sample.txt`.

Як на стейджі (той самий образ і старт — міграції структури, потім API; `/api/ready`, `/api/version`):
```bash
docker compose up --build  # або: make image && docker run -e DATABASE_URL=… -e PAYMENT_WEBHOOK_SECRET=… marketplace:local
```
CI, CD на Render, міграції / дані / індекси / seed — [`tasks/task4/spec.md`](tasks/task4/spec.md),
[`docs/deploy.md`](docs/deploy.md).

## Перевірки
```bash
make check   # ruff format + ruff check + mypy src tests perf packages + AST-правила + pytest (інтеграційні — у Docker)
make arch    # лише архітектурні правила (tests/architecture)
make test     # усі тести: unit, інтеграційні, e2e (Docker: PostgreSQL, міграції, сервіс окремим процесом)
make e2e      # лише e2e: uvicorn на мігрованій БД, справжній HTTP
make coverage # покриття рядків і гілок → docs/evidence/coverage.txt
make mutation # мутаційне тестування (mutmut) → docs/evidence/mutation-survivors.txt (класифікація — docs/mutation-report.md)
```
Завдання 3 (тестування): [`tasks/task3/spec.md`](tasks/task3/spec.md), аудит — [`tasks/task3/audit.md`](tasks/task3/audit.md).

## Завдання 5: навантаження, профіль, бібліотека
```bash
make load-up             # образ на HEAD (/version = SHA) + PostgreSQL у Docker (t5-*), migrate, create-indexes, дані
make load                # k6, 3 прогони (RUNS=3) -> docs/evidence/task5/<LABEL>/summary.md: p50/p95/p99, req/s, помилки
make profile             # один прогін під py-spy -> profile.md (CPU проти очікування), flamegraph.svg
make explain             # EXPLAIN (ANALYZE, BUFFERS) гарячих запитів, рядки, індекси -> explain.txt
make load-data           # заново: порожня БД -> міграції -> perf/dataset.sql (генератор даних)
make load-down           # прибрати контейнери t5-*
```
`LABEL=…` — назва папки результатів, `SCENARIOS=a,b` — частина сценаріїв, `RATE_SCALE=2` — удвічі більше запитів.
Відтворити етапи аудиту (`docs/evidence/task5/<мітка>`; кожен — на своєму коміті: `git switch --detach <SHA>`,
потім `make load-up` і команда; повернутися — `git switch task5/performance`):

| Мітка | SHA | Команда після `make load-up` |
|---|---|---|
| `baseline`, `baseline-profile`, `baseline` explain | `a4dce2e` | `make load LABEL=baseline` · `make profile LABEL=baseline-profile` · `make explain LABEL=baseline` |
| `baseline-without-login-register` | `a4dce2e` | `make load LABEL=… SCENARIOS=browse_catalog,categories,product_page,my_orders,seller_stats,checkout_pay` |
| `after-hashing`, `after-hashing-x3` | `a3b0cbf` | `make load LABEL=after-hashing` · `make load LABEL=after-hashing-x3 RUNS=1 RATE_SCALE=3` |
| `after`, `after-threads-1`, `after-x3` | `3c6e956` | `make load LABEL=after` · `API_ENV=PASSWORD_HASHING_THREADS=1 make load LABEL=after-threads-1` · `make load LABEL=after-x3 RUNS=1 RATE_SCALE=3` |
| `after-deadlock-fix`, `…-x3`, `…-profile` | `a26af26` | `make load` · `make load RUNS=1 RATE_SCALE=3` · `make profile` (з відповідними `LABEL=`) |

Код (`src`, `packages`, `perf`, `Dockerfile`, залежності) після `a26af26` не змінювався: на HEAD `/version` покаже
інший SHA, але той самий код, що й кінцеві виміри.

Сценарії й цілі — [`tasks/task5/spec.md`](tasks/task5/spec.md), висновки — [`tasks/task5/audit.md`](tasks/task5/audit.md);
винесена бібліотека — [`packages/password-hashing`](packages/password-hashing) (`adr/0019`).

## Де що
- `src/marketplace/{domain,application,infrastructure,presentation,main}` — шари; модулі users, sellers, catalog, orders
- `tests/architecture` — AST-правила архітектури (CQRS-запити, форма use case, збереження переходів стану)
- `docs/audit/` — аудит «invalid states should not be representable»; `docs/evidence/` — докази прогонів
- `standards/` — формат spec, шаблон ADR, Definition of Done, quality gates; `adr/` — ключові рішення
- `docs/architecture.md`, `docs/data-model.md` — діаграми модулів, потоків і моделі даних
- `ai/` — дослівні промпти й рішення (робота виконана з AI)
- `packages/password-hashing` — бібліотека хешування паролів поза циклом подій (Завдання 5), uv workspace member
- `perf/` — сценарії k6, генератор даних, harness навантаження й профілю (Завдання 5)
- `tasks/task2/` — Завдання 2: spec (прототип → БД, логер із business-process id) і аудит (зрізані кути, N+1, збої)
