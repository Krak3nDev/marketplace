# Розгортання на стейдж (Render)

Що є в репозиторії: [`render.yaml`](../render.yaml) (Blueprint: вебсервіс із `Dockerfile` + Render Postgres),
CI [`.github/workflows/code-quality.yaml`](../.github/workflows/code-quality.yaml), старт контейнера
`marketplace start` ([`src/marketplace/main/cli.py`](../src/marketplace/main/cli.py)). Чому Render — `adr/0014`.

## Як це працює
1. Коміт потрапляє в `main` лише через PR із зеленими перевірками (branch protection; назви перевірок — нижче).
2. Push у `main` запускає CI ще раз. Render бачить коміт (GitHub App), але **чекає**, доки всі перевірки коміту
   стануть зеленими (`autoDeployTrigger: checksPass`). Якщо хоч одна червона — деплою немає, працює стара версія.
3. Render збирає образ із `Dockerfile` (`RENDER_GIT_COMMIT` іде в образ як build arg) і запускає новий екземпляр:
   `marketplace start` → `alembic upgrade head` (лише структура) → uvicorn на `$PORT`.
4. **Blue-green.** Трафік іде на старий екземпляр, доки новий не відповість 2xx на `healthCheckPath: /api/ready`
   (БД відповідає і схема на head цієї версії). Потім Render перемикає трафік, а старому дає SIGTERM і 30 с.
   Якщо новий не готовий за 15 хв або падає — деплой скасовано, старий працює далі. Тому міграція структури
   мусить бути сумісною з попередньою версією коду (старий екземпляр бачить нову схему — `/api/ready` у нього
   лишається 200, «database is ahead»).
5. CI-раннер не має доступу до БД стейджу (її URL є лише в Render) і не ходить на сервер по SSH: деплой ініціює
   Render, а не Actions.

## Що зробити студенту (один раз)
Передумова (робить координатор): репозиторій публічний, на `main` увімкнено захист гілки з обов'язковими
перевірками `Format`, `Lint`, `Types`, `Architecture`, `Tests`, `Build`, `Docker`, `Commits`, без прямих push.

1. Зареєструватися на <https://render.com> через GitHub. Render просить картку для верифікації акаунта (тимчасова
   авторизація $1, не списується); free-план безкоштовний. GitHub App Render — лише на цей репозиторій.
2. Dashboard → **New → Blueprint** → дати Render доступ до репозиторію `Krak3nDev/marketplace` → гілка `main`
   (до злиття стеку — `task4/ci-cd`), файл `render.yaml`.
3. `PAYMENT_WEBHOOK_SECRET` Render генерує сам (`generateValue: true`): ніхто його не вводить і не комітить;
   переглянути — сервіс → Environment.
4. **Apply**. Render створить `marketplace-staging-db` і `marketplace-staging`, перший деплой піде одразу.
5. Перевірити у вебсервісі: Settings → Build & Deploy → *Auto-Deploy*: **After CI Checks Pass**; Health Check Path:
   `/api/ready`.
6. Перевірити сервіс (URL — угорі сторінки сервісу; наш стейдж — `https://marketplace-staging-sn2r.onrender.com`):
   ```bash
   curl -s https://<service>.onrender.com/api/version   # {"commit":"<SHA останнього коміту main>","version":"0.1.0"}
   curl -s https://<service>.onrender.com/api/ready     # {"status":"ready","schema":"<head>"}
   git rev-parse origin/main                             # має збігтися з commit
   ```
7. Seed (один раз на свіжій БД) і онлайн-індекси — див. нижче.

## Seed, оновлення даних, індекси — окремі кроки, не на старті
На free-плані немає Shell і one-off jobs, тому ці кроки запускаються з машини студента (не з CI) тим самим образом:
1. БД → **Networking / Access Control**: тимчасово додати свою IP; скопіювати **External Database URL**.
2. З того самого коміту: `make image`, потім
   ```bash
   docker run --rm -e DATABASE_URL='<External Database URL>' marketplace:local marketplace seed            # раз
   docker run --rm -e DATABASE_URL='<External Database URL>' marketplace:local marketplace create-indexes  # після деплою
   docker run --rm -e DATABASE_URL='<External Database URL>' marketplace:local marketplace update-data     # коли є що
   ```
   Повторний запуск нічого не змінює.
3. Прибрати свою IP з Access Control (у `render.yaml` `ipAllowList: []` — з інтернету БД закрита).

Чому не на старті: індекс на великій таблиці будується довго, а старт має 15 хв (у Render) — довгий старт дає цикл
«таймаут → падіння → рестарт → знову будує»; оновлення даних батчами не блокує, але й не мусить затримувати старт.

## Обмеження free-плану (чесно)
- Вебсервіс засинає після 15 хв без запитів; перший запит після сну чекає старту (до ~1 хв).
- Free Postgres **видаляється через 30 днів** після створення (+14 днів, щоб перейти на платний план). Щоб
  відновити: видалити БД у Dashboard → Blueprint → **Sync** (створить нову) → контейнер на старті сам накатить
  міграції → знову `seed`.
- Один екземпляр, 512 MB; без бекапів БД. Для навчального стейджу цього достатньо; для prod — платний план.
- `maxShutdownDelaySeconds` free-план не приймає (Blueprint відхиляє: «not supported for free tier services»), тож
  діє значення Render за замовчуванням. Zero-downtime перемикання й `ipAllowList` бази — **перевірити на першому
  деплої** (цикл нижче; Settings → Health Check; Networking бази).
- Гілка не зафіксована в `render.yaml`: сервіс деплоїть гілку, до якої прив'язано Blueprint — `task4/ci-cd`, доки
  стек не злито, потім `main` (Blueprint → Settings → Branch).

## Відкат
Render → сервіс → Events → попередній деплой → **Rollback** (або revert-коміт у `main` через PR). Схема назад не
відкочується: старіший образ бачить БД «новішою», `marketplace migrate` пропускає upgrade з попередженням,
`/api/ready` = 200, сервіс працює (тому кожна міграція сумісна з попередньою версією коду — `adr/0015`).

## Докази для здачі
- Blue-green наживо: під час деплою PR-мерджу запустити й зберегти вивід — SHA змінюється один раз, без 5xx:
  ```bash
  while true; do printf '%s ' "$(date +%T)"; curl -s -o /dev/null -w '%{http_code} ' https://<service>.onrender.com/api/ready
    curl -s https://<service>.onrender.com/api/version; echo; sleep 2; done
  ```
- `curl …/api/version` до й після мерджу PR: SHA змінився на новий коміт `main`.
- Render → сервіс → Events: деплой того самого SHA, запущений після зелених перевірок, і його лог старту
  (міграції → `Uvicorn running`).
- PR зі зламаною перевіркою (червоний CI, мердж заблоковано) — `scripts/ci-break-demo.sh`.
