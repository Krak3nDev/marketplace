# Аудит — топ-3: «зелені» тести, які не ловили реальний баг

Джерело — перший мутаційний прогін (`docs/evidence/mutation-survivors-run1.txt`, 339 мутантів вижили, 50 без
жодного тесту). Номери мутантів у таблиці відносяться до коду на `c11173b`: щоб побачити diff, прогнати `make mutation` на цьому
коміті й `uv run mutmut show <name>`. Після злиття Завдання 2 (рядки логу в командах) номери в `confirm_payment` і
`cancel_order` змістилися. Усі три прогалини закрито в одному коміті `c11173b`
(тести після першого прогону), без змін у `src/`. У `0ee9342` додано unit-перевірку для №1. Щоб наступні тести
не повторювали ці помилки, правила записано в `tasks/task3/spec.md` («Правила для тестів з аудиту»).

| # | Що пропускали зелені тести (реальний баг) | Мутант, що вижив | Тест, що закриває | Коміт |
|---|---|---|---|---|
| 1 | **Переміщення категорії не зберігалося, а тест був зелений.** `PATCH /categories/{id}` з новим `parent_category_id` повертав 204, і жоден тест не перечитував категорію. Тести перевіряли лише 409 на цикл. | `category.commands.xǁUpdateCategoryCommandǁexecute__mutmut_18`: `category.parent_category_id = parent_id` → `= None` | `test_categories_need_a_session_and_cannot_form_a_cycle` переміщує категорію і перечитує її (`GET /categories/{id}`); unit: `test_moving_and_renaming_a_category_is_stored_and_reported_by_its_id` | `c11173b`, `0ee9342` |
| 2 | **Блокування рядка замовлення при оплаті й скасуванні можна було прибрати.** Без `FOR UPDATE` два одночасні вебхуки або «оплата + скасування» можуть обидва пройти: оплачене замовлення стає скасованим, і склад повертається. Інтеграційні тести однопоточні й дивляться лише на статус-код. | `confirm_payment…mutmut_8/10/11` і `cancel_order…mutmut_4/6/7`: `for_update=True` → `None` / `False` / аргумент прибрано | `tests/application/test_order_commands.py`: `test_payment_is_recorded_under_a_row_lock`, `test_cancel_outcomes_and_lock` (in-memory репозиторій записує прапорець блокування) | `c11173b` |
| 3 | **Жоден тест не стояв точно на межі value object.** Назва з рівно 30 символів або з 1 символу, ціна рівно `MONEY_MAX` могли б отримувати 422, а тести лишалися б зеленими: жоден не брав ні крайнє допустиме значення, ні перше недопустиме. | `CategoryName…__post_init____mutmut_5`: `<= CATEGORY_NAME_MAX_LENGTH` → `<`; `…_mutmut_3`: `1 <=` → `2 <=`; `Money…__post_init____mutmut_6`: `<= MONEY_MAX` → `<`. Усього ~45 таких мутантів на всіх value objects | `tests/domain/test_value_objects.py::test_boundary`: крайнє допустиме значення, наступне за ним і код помилки, для кожного value object | `c11173b` |

## Що знайдено в другому проході
Критик показав, що 19 мутантів у звіті були позначені «еквівалентними», хоча вхідні дані їх розрізняють.
Найближчий до реального бага серед них — `submit(now=None)` / `created_at=None` при checkout. Server default у БД
ховав відсутній час, тож доменний об'єкт замовлення жив без часу створення. Ці мутанти вбито тестами в
`0ee9342` (`tests/application/test_checkout_command.py`, `test_catalog_commands.py`, перевірка lookup у
`test_log_out_revokes_only_a_live_session`). Мертві дефолтні повідомлення винятків прибрано в `92dee29`.
Деталі — `docs/mutation-report.md`.

Слід: промпти й список виправлених зауважень критика — `ai/09-task3-mutation-testing.md`.
