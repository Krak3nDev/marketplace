# spec — Завдання 4: CI/CD і розгортання

## Намір
Мій вхід (тут орфографію виправлено — `ai/10-task4-ci-cd.md`):  Власного абзацу наміру ще немає: його пишу сам. Вимоги — текст Завдання 4: CI, що блокує мердж, CD на
стейдж, межі доступу CI, міграції без простою, `/version`. Мої відповіді AI: хостинг — «Что нам подойдёт, и говорил
ли преподаватель, где это можно взять?» (провайдера не названо; AI запропонував Render — `adr/0014`); репозиторій —
«Сделать публичным».

## CI → обов'язкові перевірки `main` (`.github/workflows/code-quality.yaml`, `adr/0013`)
`Format`, `Lint`, `Types` (mypy strict), `Architecture` (10 AST-правил), `Tests` (unit + інтеграційні на PostgreSQL
+ кроки деплою), `Build` (`uv build`), `Docker` (образ мігрує порожню БД, `/api/ready` 200, `/api/version` = SHA),
`Commits` (Conventional Commits кожного коміту PR; локально — lefthook `commit-msg`). Уже опубліковані коміти, що
порушують правило, не переписуються: вони в `scripts/commit-exemptions.txt` із причиною.

## Політика мерджа
У `main` — лише PR з усіма 8 зеленими перевірками; для адміністратора теж; force push і видалення заборонено.
Злиття — merge-комітом. Стек PR зливається згори вниз (4 → 3 → 2 → 1 → `main`): workflow із цими job-ами є лише
від Завдання 4, тож PR Завдання 1 отримає всі 8 перевірок, коли в нього злито стек.

## CD і межі доступу (`adr/0014`, `docs/deploy.md`)
Стейдж — Render (`render.yaml`): коміт у `main` деплоїться лише після зелених перевірок. CI не має доступу до БД
стейджу і не ходить по SSH — деплой ініціює Render. Міграції структури — в образі на старті (`marketplace start`),
однаково на стейджі й prod; дані (`update-data`), онлайн-індекси (`create-indexes`, `CONCURRENTLY`) і seed — окремі
ідемпотентні кроки; blue-green — трафік лише після `200` на `/api/ready` (`adr/0015`).

## Критерії прийняття → докази
1. Кожне порушення фарбує рівно свій job, мердж заблоковано → `docs/evidence/task4-ci-red-runs.md` (PR на GitHub).
2. Conventional commits у хуку й CI, винятки задокументовано → `tests/ci/test_check_commits.py`,
   `docs/evidence/task4-commit-msg-hook-blocks.txt`.
3. Образ мігрує й стартує API; повторний старт нічого не змінює; старт на новішій БД працює → job `Docker`,
   `docs/evidence/task4-container-start.txt`, `tests/integration/test_deploy_steps.py`.
4. `/api/ready` 503 до міграцій і без БД, 200 на head; `/api/version` = SHA → `test_deploy_steps.py`,
   `tests/test_version.py`.
5. Кроки даних, індексів і seed — окремі й ідемпотентні; кожен — один business process у логах → `test_deploy_steps.py`.
6. `main` → стейдж; `curl https://<service>.onrender.com/api/version` = `git rev-parse origin/main` (після того, як
   я створю сервіс на Render).

## Поза обсягом
Prod (той самий образ і старт, другий сервіс); автозапуск `update-data` / `create-indexes` після деплою (на
free-плані немає jobs — вручну тим самим образом, `docs/deploy.md`); переписування старих міграцій з `UPDATE`;
бекапи й preview-середовища.
