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
docker compose up -d database
uv run alembic upgrade head
uv run uvicorn marketplace.main.web_entrypoint:main --factory --reload
```

Як на стейджі (той самий образ і старт — міграції структури, потім API; `/api/ready`, `/api/version`):
```bash
docker compose up --build  # або: make image && docker run -e DATABASE_URL=… -e PAYMENT_WEBHOOK_SECRET=… marketplace:local
```
CI, CD на Render, міграції / дані / індекси / seed — [`tasks/task4/spec.md`](tasks/task4/spec.md),
[`docs/deploy.md`](docs/deploy.md).

## Перевірки
```bash
make check   # ruff format + ruff check + mypy src tests + AST-правила + pytest (інтеграційні — у Docker)
make arch    # лише архітектурні правила (tests/architecture)
```

## Де що
- `src/marketplace/{domain,application,infrastructure,presentation,main}` — шари; модулі users, sellers, catalog, orders
- `tests/architecture` — AST-правила архітектури (CQRS-запити, форма use case, збереження переходів стану)
- `docs/audit/` — аудит «invalid states should not be representable»; `docs/evidence/` — докази прогонів
- `standards/` — формат spec, шаблон ADR, Definition of Done, quality gates; `adr/` — ключові рішення
- `docs/architecture.md`, `docs/data-model.md` — діаграми модулів, потоків і моделі даних
- `ai/` — дослівні промпти й рішення (робота виконана з AI)
