# spec — Marketplace API

> Намір (мій вхід, дослівно): «это просто маркетплейс получается»; модель — «много продавцов (как в коде)»;
> головне в інженерній частині — «Invalid states unrepresentable, ошибки как типы + CQRS, строгие проверки в
> конвейере, cqrs + чистая архитектура, type safety через mypy, linters: ruff».

## Що і навіщо
HTTP API маркетплейсу з багатьма продавцями: будь-який зареєстрований користувач купує і може відкрити власний
магазин. Ціни беруться лише з каталогу, оплату підтверджує лише платіжний провайдер.

## Критерії прийняття (сценарії)
1. **Обліковий запис.** Реєстрація (`Registered | EmailTaken`), вхід (`LoggedIn | InvalidCredentials`), вихід; сесія
   в cookie; без живої сесії — 401.
2. **Магазин і товари.** Користувач відкриває один магазин (лише на себе), виставляє товари з ціною, знижкою
   0–100 % і залишком, змінює і знімає їх з продажу; категорії — дерево без циклів.
3. **Замовлення й оплата.** Покупець оформлює замовлення товарів одного продавця за цінами каталогу (знижка
   застосована, склад зарезервовано); оплату приймає лише підписаний вебхук провайдера з точною сумою (повтор —
   ідемпотентний); скасування — до оплати, склад повертається.
4. **Відвантаження.** Оплачене замовлення відвантажує лише його продавець (трек-номер необов'язковий).
5. **Статистика продавця.** Замовлення за статусами і виручка по днях (1–365) лише свого магазину; не продавцю — 403.
6. **Помилки.** Неможливе значення — 422; очікуваний відмовний результат — 401/403/404/409 у `application/problem+json`
   з `code`; чуже замовлення/товар/магазин виглядає як відсутнє (404).

## Модулі та взаємодія
Вертикальні модулі `users`, `sellers`, `catalog` (products, categories), `orders` (+ payments); у кожному шари
`presentation → application → domain`, `infrastructure` реалізує порти домену. Запис — `*Command`
(вхід — frozen `*Request`, вихід — sum type результатів, розбір через `match`); читання — `*Query` → `TypedDict`
через `json_object` (CQRS). Межі перевіряють AST-правила (`tests/architecture`).

```mermaid
erDiagram
    users ||--o{ sessions : "has"
    users ||--o| seller_profiles : "opens"
    users ||--o{ orders : "places"
    seller_profiles ||--o{ products : "sells"
    categories ||--o{ products : "groups"
    categories ||--o{ categories : "parent of"
    orders ||--|{ order_items : "contains"
    seller_profiles ||--o{ order_items : "sells line"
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
uv, ruff, strict mypy без явного `Any`; AST-правила й тести в lefthook і CI; `alembic check` без розбіжностей.
