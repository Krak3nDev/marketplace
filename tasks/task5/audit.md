# Аудит — Завдання 5: боттлнеки проти реальних цифр

Усі цифри — `make load` (3 прогони × 60 с, ≈100 запитів/с, медіана [min–max] прогонів), образ на коміті, який
повернув `/version`; ноутбук Apple M5 Pro, Docker Desktop, API 1 CPU / 512 МБ, БД 2 CPU (`adr/0018`).

| Етап (`docs/evidence/task5/…`) | SHA | p50 | p95 | p99 | помилки | відмов БД | CPU API / throttled за хв |
|---|---|---|---|---|---|---|---|
| `baseline` | `a4dce2e` | 102 мс | 936 [359–1053] мс | 1638 мс | 0.63 % | 63 / 0 / 38 | 66–72 % / 0.2–0.9 с |
| `baseline-without-login-register` (−2.5 з 98 зап./с) | `a4dce2e` | 3.3 мс | 16 [15–21] мс | 31 мс | 0 | 0 | 20–29 % / 0 |
| `after-hashing` (бібліотека, 2 потоки) | `a3b0cbf` | 5.2 мс | 65 [46–99] мс | 348 мс | 0 | 0 | 60–73 % / 14–28 с |
| `after` (+ індекс, пул 10 + 10; 2 потоки) | `3c6e956` | 4.4 мс | 58 [54–65] мс | 350 мс | 0 | 0 | 67–70 % / 21–22 с |
| `after-threads-1` (той самий код, 1 потік, одразу після `after`) | `3c6e956` | 2.2 мс | 16.8 [15.9–17.2] мс | 200 мс | 0 | 0 | 58–61 % / 2–4 с |
| `recheck-3c6e956-threads-1` (те саме, наприкінці сесії) | `3c6e956` | 3.3 мс | 27 [20–55] мс | 207 мс | 0 | 0 | 60–79 % / 4–14 с |
| `final` (1 потік за замовчуванням) | `116930d` | 3.2 мс | 27 [24–35] мс | 214 мс | 0 | 0 | 65–67 % / 5–10 с |
| `after-deadlock-fix` (кінцевий код) | `a26af26` | 3.1 мс | 26 [24–28] мс | 220 мс | 0 | 0 | 63–67 % / 6–9 с |
| 3× частота: `after-hashing-x3` → `after-x3` → `after-deadlock-fix-x3` | `a3b0cbf` → `3c6e956` → `a26af26` | — | — | — | 52 % → 84 % → 42 % | 8 608 → 0 → 0 | 99.5 % → 33 % → 99.8 % |

Усі цілі spec (p95 за сценаріями, < 1 % помилок, 0 відкинутих ітерацій) виконані вже в `after` (`3c6e956`) і на
кінцевому коді: k6 exit 0 у кожному прогоні. RSS процесу API — 84–92 МБ на старті, ≤ 115 МБ при цільовій частоті, ≤ 162 МБ під 3× (`resources.csv`): пам'ять не боттлнек.

## Гіпотези з коду (записані до базової лінії, коміт `407a61a`) → вердикт за цифрами
| # | Кандидат | Вердикт |
|---|---|---|
| H1 | bcrypt синхронно в циклі подій | **підтверджено, №1**: 70.8 % зайнятих семплів циклу — `hasher.py` (`baseline-profile/profile.md`); без login/register p95 936 → 16 мс |
| H2 | пул 20 + 200 проти `max_connections=100` | **підтверджено**: 63 / 0 / 38 відмов `too many clients` за прогін, 8 608 при 3× (`after-hashing-x3`) |
| H3 | сесія на кожному запиті (друге з'єднання) | як латентність — **спростовано** (`UPDATE sessions` 0.04–0.06 мс); як вкладене взяття з'єднання — **підтвердилося під 3×**: дедлок пулу (№2) |
| H4 | лог кожного SQL | у базовій лінії 2.6 % зайнятих; після бібліотеки 12.7 % (`final-profile`) — наступний кандидат, не змінювався |
| H5 | `/orders/me` без індексу | **підтверджено, але дрібне**: Seq Scan 60 000 рядків, 1.49 мс → Bitmap Index Scan 0.12 мс; фільтр PostgreSQL сам опускає в скан |
| H6 | `OFFSET`, `daily-revenue` | глибока сторінка (offset 9000) 13.7 мс, звіт продавця 6.3 мс — у межах цілей, не змінювалось |

## Топ-3 боттлнеки
1. **Хешування паролів блокувало цикл подій** — 2.5 % запитів (login/register) забирали ~70 % часу циклу, і кожен
   запит, що приходив під час хешу, чекав до 0.2 с: p95 усієї суміші 936 мс за медіани 102 мс. Виправлення:
   модуль винесено в бібліотеку `packages/password-hashing` (`119ac9e`, `83586eb`, `adr/0019`), хеш іде через
   ін'єктований пул потоків. p95 936 → 65 мс; далі новий обмежувач — квота CPU: два потоки хешування + цикл
   перевищували 1 CPU, контейнер «душився» 21 с за хвилину. Один потік, у тій самій сесії одразу після: p95 58 →
   17 мс, throttled 21 → 3 с (`after` → `after-threads-1`; за замовчуванням — `116930d`). Той самий код і
   налаштування наприкінці сесії дали 27 [20–55] мс (`recheck-…`), як і кінцевий код (26 мс): 17 ↔ 27 мс — дрейф
   хоста між сесіями, не код. Кінцеве «після» — `a26af26`: p95 936 → 26 мс, p99 1638 → 220 мс, помилок 0.63 % → 0;
   різниця на порядок більша за розкид.
2. **З'єднання з БД: ліміт і дедлок пулу.** Пул дозволяв 220 з'єднань при 100 на сервері — під затримками
   PostgreSQL відмовляв (`da2fe25`: 10 + 10, тайм-аут 5 с, `adr/0020`). Стрес 3× показав, що обмеження мало:
   20 з 20 з'єднань стояли `idle in transaction` при CPU 33–47 %: спершу логіни тримали транзакцію під час хешу
   (`02569e0`), потім — перевірка сесії: запит тримав своє з'єднання, а `save_expiry` чекав друге (дедлок пулу;
   `74d8a32`, тест на пулі з одного з'єднання — `tests/integration/test_pool_deadlock.py`). Після: при 3× сервер
   обслуговує 204 запити/с замість 157, помилок 42 % замість 84 %, і межею став CPU (99.8 %), а не пул.
3. **`/orders/me` читав усю таблицю замовлень** — індекс `ix_orders_user_id` онлайн-кроком (`47137f3`,
   `adr/0020`): план 1.49 → 0.12 мс, буферів 751 → 82. На латентності суміші — у межах розкиду: при 60 000
   замовлень це не боттлнек, а лінійне зростання на майбутнє; чесний розмір цього виправлення.

## Базовий модуль не знає реалізацій
- Ядро `password_hashing` (`contract.py`, `hasher.py`, `runners.py`) імпортує лише stdlib і сам пакет; bcrypt —
  лише `bcrypt_algorithm.py` (екстра `[bcrypt]`); `marketplace` не імпортує ніхто з бібліотеки — AST-правило 11
  (`tests/architecture/test_library_boundary.py`), з прикладами, що порушення ловиться.
- Контракт — Protocol-и `HashAlgorithm`, `BlockingRunner` і `PasswordTooLong`; ресурс (пул потоків, розмір,
  закриття) створює й закриває контейнер dishka (`main/di/providers.py: PasswordHashingProvider`), алгоритм і
  вартість обирає теж він. Домен знає лише свій порт `PasswordHasher`; адаптер — `infrastructure/hasher.py`.
- Тести бібліотеки — проти фейків її Protocol-ів і проти bcrypt (`packages/password-hashing/tests`, 18).

## Де вихід AI розійшовся зі spec / зрізані кути
| # | Що розійшлося (проти якого пункту spec) | Слід | Виправлення |
|---|---|---|---|
| 1 | 2 потоки хешування за замовчуванням — вибрані без виміру (критерій 4: рішення за даними): throttled 21 с/хв, p95 58 мс | `ai/11`, «Two hashing threads…»; `after` проти `after-threads-1` | `3c6e956` (налаштування) → `116930d` (1 потік, виміряно) |
| 2 | Перше «виправлення» пулу під 3× дало більше помилок (84 % проти 52 %): обмежило з'єднання, але не те, що їх тримає | `ai/11`, «Its first fixes were not enough»; `pool-x3-idle-in-transaction` | новий критерій 6 (`a26af26`, уточнено `cf44d23`) → `02569e0`, `74d8a32` |
| 3 | Пароль 73–128 байт — 500 замість 422 (кореневий `spec.md`, критерій 5: «неможливе значення — 422»): bcrypt>=5 падає на > 72 байт; перевірено — старий хеш `a4dce2e` на цьому застосунку дає 500 `INFRA_SERVER_UNEXPECTED` | `ai/11`, «Found on the way»; тести бібліотеки | `dc61e79` |

Ще один зрізаний кут harness: перша пробна профілізація — два py-spy одночасно, прогін значно повільніший; тепер
один рекордер, профільований прогін окремо від повторів (`adr/0018`).

## Що лишилось
- Квота CPU: 1 CPU на один процес із bcrypt — login p95 ≈ 0.4–0.5 с; масштаб — більше CPU / процесів (поза обсягом).
- Лог кожного SQL на DEBUG (12.7 % зайнятого часу) і `OFFSET`-пагінація — наступні кандидати.
- Під 3× помилки лишаються (CPU — межа): 503 з пулу, PostgreSQL нікому не відмовляє. `idle in transaction` під 3×
  — до 14: при CPU 99.8 % транзакція запиту «простоює», поки її цикл чекає на CPU; критерій 6 у першому
  формулюванні («жодного idle») для такого режиму був надто суворий і уточнений (`ai/11`). Обмеження частоти
  login не зроблено.

## Докази до ADR 0019 і 0020 (перенесено з ADR: вимірювання й тести — тут, рішення — там)

### ADR 0019 — бібліотека хешування
- Good: the event loop keeps serving while a hash runs: p95 of the mix 936 → 65 ms (`after-hashing`), 26 ms on the
  final code with one hashing thread (`after-deadlock-fix`), every target met;
  a password over bcrypt's 72-byte limit is now a 422 instead of an unhandled 500 (found by the library's tests:
  bcrypt>=5 raises on more than 72 bytes, while `Password` allows 128 characters).
- Bad: the hash still costs ~0.2 s of CPU; on a 1-CPU instance logins compete with requests for the CPU. With two
  hashing threads the container hit its CPU quota (throttled 14–28 s a minute, p95 58–65 ms); one thread, now the
  default (`PASSWORD_HASHING_THREADS`), 2–9 s and p95 17–27 ms. A flood of logins queues in the semaphore without a bound — rate limiting of
  `/auth/login` is not done.
- Watch: `HashingConfig.threads` / `max_concurrent` must follow the instance's CPU count; tests that build
  `Config` get the defaults (cost 12) unless they pass a `HashingConfig`.

### ADR 0020 — індекс `orders(user_id)` і обмежений пул
- After (`docs/evidence/task5/after/`, `3c6e956`): no refused connections, at most 12 in use; the plan of
  `/orders/me` is a Bitmap Index Scan, 1.49 → 0.12 ms (`after/explain.txt`). The index's effect on the latency of
  the whole mix is within the spread — the honest size of this fix at 60 000 orders.
- The bound alone was not enough: at 3× the rate (`after-x3`) no connection was refused, but 84 % of requests timed
  out in the pool while the CPU was a third used — the 20 connections sat idle in transactions (logins during the
  hash, `02569e0`; the identity check holding one connection while asking for a second, a pool deadlock,
  `74d8a32`). After both: 42 % errors at 3×, 204 req/s served, the CPU (99.8 %) is the limit
  (`after-deadlock-fix-x3`).
- Rule that follows: the identity check never holds a connection while it asks for a second, when it is the
  request's first statement (every route asks who is signed in first). A command that reads before asking would
  still nest (`by_id` falls back to the request's connection) — watch it. `tests/integration/test_pool_deadlock.py`
  serves `/orders/me`, the seller statistics, checkout and logout from a pool of one connection.
- Watch: `POOL_SIZE + MAX_OVERFLOW` per instance × instances must stay well under `max_connections`
  (`tests/infrastructure/test_connection_pool.py`); `marketplace create-indexes` must run after this deploy.
