# spec — Завдання 4: CI/CD і розгортання

## Намір
Мій вхід (орфографію виправлено, `ai/10-task4-ci-cd.md`): 
Тобто вимоги — текст Завдання 4: «CI, що блокує мердж, і CD на стейдж», межі доступу CI, міграції без простою,
`/version`. Мої відповіді на питання AI: хостинг — «Что нам подойдёт, и говорил ли преподаватель, где это можно
взять?» (викладач провайдера не називав; AI запропонував Render — `adr/0014`); репозиторій — «Сделать публичным».

## Перевірки в CI (`.github/workflows/code-quality.yaml`; кожна — окремий job, назва = required check)
| Job | Що | Блокує |
|---|---|---|
| `Format` / `Lint` | `ruff format --check`, `ruff check` | стиль, лінт |
| `Types` | `mypy src tests` (strict, без явного `Any`) | помилки типів |
| `Architecture` | `pytest tests/architecture` | 9 AST-правил шарів і CQRS |
| `Tests` | `pytest`: unit + інтеграційні (PostgreSQL у testcontainers) + кроки деплою | регресії |
| `Build` / `Docker` | `uv build`; образ збирається, мігрує порожню БД, `/api/ready` 200, `/api/version` = SHA | збірку й старт |
| `Commits` (PR) | `scripts/check_commits.py` по кожному не-merge коміту PR; локально — lefthook `commit-msg` | не conventional commits |

## Політика мерджа
У `main` — лише через PR, усі 8 перевірок обов'язкові й зелені; прямий push у `main` заборонено (branch protection).
Історія не переписується: злиття — merge-комітом.

## CD і межі доступу
Ціль — стейдж на Render (`render.yaml`, кроки — `docs/deploy.md`). Коміт у `main` → Render деплоїть його лише
після зелених перевірок (`autoDeployTrigger: checksPass`). CI-раннер не має URL/пароля БД стейджу (вони лише в
Render) і не ходить по SSH: деплой ініціює Render. Міграції — у самому образі, під час старту контейнера
(`marketplace start`), тим самим механізмом на стейджі й на prod.

## Міграції без простою (`adr/0015`)
- **Структура** (блокуючі) — `alembic upgrade head` на старті, під advisory-lock і `lock_timeout 5s`: зависла DDL
  падає, а не ставить у чергу всі запити; стара версія тоді працює далі.
- **Дані** (неблокуючі) — `marketplace update-data`: батчами, кожен батч — коротка транзакція; після деплою.
- **Індекси** — `marketplace create-indexes`: `CREATE INDEX CONCURRENTLY`, окремо від старту (довга побудова на
  старті з таймаутом дає цикл «таймаут → падіння → рестарт»); перерваний INVALID-індекс перебудовується.
- **Seed** — `marketplace seed`, окремо від міграцій, раз на свіжу БД, ідемпотентний.
- **Blue-green** — нова версія отримує трафік лише після `200` на `healthCheckPath: /api/ready`; до того працює
  стара. Тому міграція структури сумісна з попередньою версією коду (expand → backfill → contract).

## Критерії прийняття → докази
1. Брудний PR не мерджиться: кожне порушення фарбує рівно свій job → `scripts/ci-break-demo.sh` (7 гілок, локальний
   прогін — `docs/evidence/task4-ci-break-demo.txt`); на GitHub — 7 PR, у кожному червоний рівно свій job і стан
   BLOCKED: `docs/evidence/task4-ci-red-runs.md`.
2. Conventional commits: хук і CI → `tests/ci/test_check_commits.py`, `docs/evidence/task4-commit-msg-hook-blocks.txt`.
3. Образ стартує API, спершу мігрує; повторний старт нічого не змінює → job `Docker`,
   `docs/evidence/task4-container-start.txt`, `tests/integration/test_deploy_steps.py`.
4. `/api/ready`: 503 до міграцій і без БД; 200 на head і коли БД новіша (стара версія під час blue-green, вона ж
   стартує після відкату — `migrate` пропускає upgrade) → `test_deploy_steps.py`. `/api/version` → SHA коміту → `tests/test_version.py`, job `Docker`.
5. Індекси CONCURRENTLY, дані батчами, seed — окремі й ідемпотентні; `alembic check` не чіпає онлайн-індекси
   → `test_deploy_steps.py`.
6. CD: `main` → стейдж після зелених перевірок; сервіс доступний з інтернету → `render.yaml`,
   `tests/ci/test_render_blueprint.py`; `curl https://<service>.onrender.com/api/version` = SHA `main` (після
   створення сервісу студентом).

## Поза обсягом
- Prod-середовище — його немає; механізм той самий образ і той самий старт, тож додається другим сервісом.
- Автозапуск `update-data` / `create-indexes` після деплою — на free-плані немає Shell, jobs і `preDeployCommand`;
  запускаються вручну тим самим образом з машини студента (`docs/deploy.md`), не з CI.
- Переписування старих міграцій з `UPDATE` усередині (`b4e8a1c9d2f3`, `5b1e0c7d2a91`, `9c3d2f1a7b64`) — вони вже
  застосовані, історію не переписуємо; правило діє для нових.
- Бекапи БД, preview-середовища на PR — не входять у free-план і не вимагаються завданням.
