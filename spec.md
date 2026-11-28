# spec — Marketplace API

> Мій вхід (орфографію виправлено): «Ну, это просто маркетплейс получается»; модель — «много продавцов (как в коде)»;
> головне — «Invalid states unrepresentable, ошибки как типы + CQRS, строгие проверки в конвейере, CQRS + чистая
> архитектура, type safety — через mypy, линтеры: ruff». Розділ «Що і навіщо» за моєю вказівкою сформулював ШІ з наявних сценаріїв
> і рішень у коді; я його перевірив і приймаю.

## Що і навіщо
**Проблема.** Невеликому продавцю потрібно продавати без власного сайту, платіжної інтеграції й обліку залишків, а
покупцю — бути певним, що заплатить чесну ціну і що замовлення не «оплатить» хтось інший.

**Для кого.** Будь-який зареєстрований користувач — покупець; той самий користувач може відкрити один магазин і стати
продавцем. Анонім бачить каталог, але нічого не змінює. Платіжний провайдер — окремий учасник без сесії.

**Що головне.** Для покупця — ціна береться лише з каталогу (з урахуванням знижки) і не змінюється після оформлення;
гроші списуються один раз. Для продавця — склад не продається двічі, а чужі замовлення й товари йому не видно.

**Чому так влаштовано.**
- *Ціна лише з каталогу* — клієнт інакше може надіслати будь-яку ціну; рядок замовлення зберігає знімок ціни й назви.
- *Оплата лише від провайдера* — підтвердження перевіряється підписом і точною сумою; повтор не платить двічі.
- *Один продавець на замовлення* — відвантажує, рахує виручку й відповідає за замовлення рівно один магазин.
- *Резерв складу при оформленні* — покупець не платить за товар, якого вже немає.
- *Чуже виглядає як відсутнє* — по id не можна дізнатися, що існують чужі замовлення чи товари.

## Критерії прийняття (сценарії) → тести (`tests/integration/test_api.py`)
1. **Обліковий запис.** Реєстрація (`Registered | EmailTaken`), вхід (`LoggedIn | InvalidCredentials`), вихід; сесія
   в cookie; без живої сесії — 401. → `test_register_rejects_invalid_value`, `test_login_failures_are_one_401_and_email_taken_is_409`, `test_no_session_is_401_problem`
2. **Магазин і товари.** Користувач відкриває один магазин (лише на себе), виставляє товари з ціною, знижкою
   0–100 % і залишком, змінює і знімає їх з продажу; категорії — дерево без циклів.
   → `test_a_shop_belongs_to_whoever_opens_it`, `test_catalog_rejects_impossible_values_and_reports_outcomes`, `test_categories_need_a_session_and_cannot_form_a_cycle`
3. **Замовлення й оплата.** Замовлення товарів одного продавця за цінами каталогу (знижка застосована, склад
   зарезервовано); оплату приймає лише підписаний вебхук провайдера з точною сумою (повтор — ідемпотентний);
   скасування — до оплати, склад повертається. → `test_checkout_ignores_client_price_and_title`, `test_checkout_reserves_stock_and_rejects_more_than_left`, `test_checkout_rejects_products_of_two_sellers`, `test_client_cannot_mark_order_paid`, `test_webhook_*`, `test_others_cannot_cancel_an_order`
4. **Відвантаження.** Оплачене замовлення відвантажує лише його продавець. → `test_only_the_seller_of_the_order_fulfils`
5. **Статистика продавця.** Замовлення за статусами і виручка по днях (1–365) лише свого магазину; не продавцю — 403.
   → `test_stats_show_only_the_current_sellers_orders`, `test_daily_revenue_rejects_days_out_of_range`
6. **Помилки.** Неможливе значення — 422; очікувана відмова — 401/403/404/409 у `application/problem+json` з `code`;
   чуже замовлення/товар/магазин виглядає як відсутнє (404). → перевіряється в тестах 1–5

## Модулі та взаємодія
Вертикальні модулі з шарами `presentation → application → domain`, `infrastructure` реалізує порти домену
(діаграми — [`docs/architecture.md`](docs/architecture.md)):
- `users` дає всім модулям поточного користувача (`IdProvider`, сесія в cookie);
- `catalog` перевіряє категорію і власника товару через `sellers`;
- `orders` бере ціну, назву й залишок з `catalog` (рядки заблоковані), право відвантажити — з `sellers`;
- оплату в `orders` переводить лише порт `PaymentProvider` (HMAC-підпис вебхука).

Запис — `*Command` (frozen `*Request` → sum type результатів, `match` у presentation); читання — `*Query` →
`TypedDict` (CQRS). Межі перевіряють AST-правила (`tests/architecture`).

## Дані та зв'язки
Повна модель з полями й CHECK-обмеженнями — [`docs/data-model.md`](docs/data-model.md).

```mermaid
erDiagram
    users ||--o{ sessions : "logs in"
    users ||--o| seller_profiles : "opens"
    users ||--o{ orders : "places"
    seller_profiles ||--o{ products : "sells"
    categories ||--o{ products : "groups"
    categories ||--o{ categories : "parent of"
    orders ||--|{ order_items : "contains"
    seller_profiles ||--o{ order_items : "ships"
```


## Як оновлюються дані
Перевірено реальними запитами: знімок усіх таблиць до й після кожного кроку
(`test_data_changes_per_scenario`, трейс — `docs/evidence/task1-data-changes.md`).

| Сценарій | Зміни |
|---|---|
| вхід | `sessions` +рядок (`expires_at` = зараз + 2 год) |
| будь-який запит із сесією | `sessions.expires_at` продовжується (ковзний строк) |
| checkout | `orders` +рядок PENDING_PAYMENT; `order_items` +рядок (знімок назви й ціни зі знижкою); `products.stock_quantity` −к-сть, `updated_at` |
| вебхук оплати (без сесії) | `orders`: PAID, `transaction_id` (унікальний), `paid_at`, `updated_at` |
| відвантаження | `orders`: FULFILLED, `shipped_at`, `tracking_number`, `updated_at` |
| скасування | `orders`: CANCELLED, `cancelled_at`, `updated_at`; `products.stock_quantity` +к-сть, `updated_at` |
| вихід | `sessions.revoked_at` |

Стан замовлення — sum type `Draft | PendingPayment | Paid | Fulfilled | Cancelled` на одній таблиці; CHECK-обмеження
БД забороняють стани, яких не збирають типи.

## Поза обсягом (запропонував ШІ з обмежень коду, я затверджую на рев'ю)
Повернення коштів; закінчення резерву неоплаченого замовлення; ролі адміністратора (категорії створює будь-який
користувач із сесією); кілька валют; адреса і статус «доставлено»; відгуки; замовлення від кількох продавців.

## Інженерні критерії
Invalid states unrepresentable (value objects, sum types, CHECK); помилки як типи + глобальний обробник для решти;
CQRS і залежності всередину. Quality gates — [`standards/quality-gates.md`](standards/quality-gates.md),
рішення — [`adr/`](adr/), Definition of Done — [`standards/definition-of-done.md`](standards/definition-of-done.md).
