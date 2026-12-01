# spec — Marketplace API (Завдання 1: фундамент і структура)

> **Намір — мої слова** (дослівно — `ai/07`, розділ «My inputs quoted in spec.md»; тут орфографію виправлено): «скопируй маркетплейс из той репы»; модель — «много
> продавцов (как в коде)»; сценарії — «продавец: магазин и товары; покупатель: заказ и оплата; плюс всё, что уже есть
> в коде»; головне — «Invalid states unrepresentable, ошибки как типы + CQRS, строгие проверки в конвейере, CQRS и
> чистая архитектура, type safety через mypy, линтер ruff». Постановка для AI — текст Завдання 1.

## Правила домену (запропонував ШІ в `ai/03`; я прийняв на рев'ю PR, мої відповіді — `ai/04`, `ai/05`)
- Ціна і назва в замовленні — лише з каталогу (зі знижкою), знімок у рядку; клієнтська ціна ігнорується.
- Оплату підтверджує лише підписаний вебхук провайдера з точною сумою; повтор тієї ж транзакції нічого не змінює.
- Одне замовлення — один продавець; склад резервується при оформленні й повертається при скасуванні.
- Чуже замовлення, товар чи магазин відповідає як відсутнє (404); статистика — лише свого магазину, не продавцю 403.

## Критерії прийняття → тести (`tests/integration/test_api.py`)
1. Реєстрація, вхід, вихід; сесія в cookie з ковзним строком; без живої сесії — 401.
   → `test_login_failures_are_one_401_and_email_taken_is_409`, `test_no_session_is_401_problem`, `test_a_read_only_request_still_slides_the_session`
2. Один магазин на користувача (лише на себе); товари з ціною, знижкою 0–100 %, залишком; категорії без циклів.
   → `test_a_shop_belongs_to_whoever_opens_it`, `test_catalog_rejects_impossible_values_and_reports_outcomes`, `test_categories_need_a_session_and_cannot_form_a_cycle`
3. Замовлення за цінами каталогу з резервом складу; оплата — лише вебхуком; скасування до оплати.
   → `test_checkout_ignores_client_price_and_title`, `test_checkout_reserves_stock_and_rejects_more_than_left`, `test_client_cannot_mark_order_paid`, `test_webhook_*`
4. Відвантажує лише продавець замовлення; статистика лише свого магазину.
   → `test_only_the_seller_of_the_order_fulfils`, `test_stats_show_only_the_current_sellers_orders`
5. Неможливе значення — 422; очікувана відмова — 401/403/404/409 у `application/problem+json` з `code`.
   → `test_register_rejects_invalid_value`, `test_catalog_rejects_impossible_values_and_reports_outcomes`, `test_no_session_is_401_problem`, `test_daily_revenue_rejects_days_out_of_range`
6. Структура: вертикальні модулі, шари `presentation → application → domain`, залежності всередину; запис — Command,
   читання — Query → `TypedDict` — перевіряють AST-правила (`tests/architecture`) у lefthook і CI.
7. Кожен коміт проходить format, lint, mypy strict, AST-правила, smoke, build ([`standards/quality-gates.md`](standards/quality-gates.md)).

## Поза обсягом (запропонував ШІ з обмежень коду; підтверджую на рев'ю)
Повернення коштів; закінчення резерву неоплаченого замовлення; ролі адміністратора; кілька валют; адреса й статус
«доставлено»; відгуки; замовлення від кількох продавців.

## Детальніше
Модулі й потоки — [`docs/architecture.md`](docs/architecture.md); дані, обмеження і як кожен сценарій змінює
таблиці — [`docs/data-model.md`](docs/data-model.md); рішення — [`adr/`](adr/); стандарти — [`standards/`](standards/).
