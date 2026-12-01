# Data model

Tables from `src/marketplace/infrastructure/persistence/tables/` (migrations agree: `alembic check` runs in the test
suite). Value objects are what the code sees; the column is what PostgreSQL stores.

```mermaid
erDiagram
    users {
        int user_id PK
        string first_name "PersonName 1-30"
        string last_name "PersonName 1-30"
        string email UK "Email, domain lowercased"
        string hashed_password "PasswordHash"
        string phone "Phone 8-20 digits"
        timestamptz registered_at
    }
    sessions {
        string session_id PK "uuid4, cookie"
        int user_id FK
        timestamptz created_at
        timestamptz expires_at "slides on every request"
        timestamptz revoked_at "NULL = not logged out"
        string user_agent
        string ip_address
    }
    seller_profiles {
        int seller_id PK
        int user_id FK,UK "one shop per user"
        string store_name "StoreName 1-255"
        text contact_info "ShopText, NOT NULL"
        text return_policy "ShopText, NOT NULL"
        text delivery_terms "ShopText, NOT NULL"
        bool is_active
    }
    categories {
        int category_id PK
        string name "CategoryName 1-30"
        int parent_category_id FK "NULL = root; no cycles"
    }
    products {
        int product_id PK
        string name "ProductName 1-255"
        text description "ProductDescription or NULL"
        numeric price "Money, >= 0, cents"
        int discount "DiscountPercent 0-100"
        int stock_quantity "StockQuantity >= 0"
        int owner_id FK "seller_profiles"
        int category_id FK "RESTRICT"
        bool is_active "false = archived"
    }
    orders {
        int order_id PK
        int user_id FK "buyer"
        string status "DRAFT | PENDING_PAYMENT | PAID | FULFILLED | CANCELLED"
        string transaction_id UK "PAID, FULFILLED only"
        timestamptz paid_at "PAID, FULFILLED only"
        string tracking_number "FULFILLED only, optional"
        timestamptz shipped_at "FULFILLED only"
        timestamptz cancelled_at "CANCELLED only"
    }
    order_items {
        int order_id PK,FK
        int product_id PK "snapshot, no FK"
        string title "product name at checkout"
        int quantity "Quantity >= 1"
        numeric price_at_purchase "Money, sale price at checkout"
        int seller_id FK "who ships the line"
    }

    users ||--o{ sessions : "logs in"
    users ||--o| seller_profiles : "opens"
    users ||--o{ orders : "places"
    seller_profiles ||--o{ products : "sells"
    categories ||--o{ products : "groups"
    categories ||--o{ categories : "parent of"
    orders ||--|{ order_items : "contains"
    seller_profiles ||--o{ order_items : "ships"
```

## Constraints that make invalid rows impossible

| Table | Constraint | Keeps out |
|---|---|---|
| orders | `(status IN ('PAID','FULFILLED')) = (transaction_id IS NOT NULL AND paid_at IS NOT NULL)` | paid without a payment, payment on an unpaid order |
| orders | `(status = 'FULFILLED') = (shipped_at IS NOT NULL)` | shipped but not fulfilled and vice versa |
| orders | `status = 'FULFILLED' OR tracking_number IS NULL` | a tracking number before shipping |
| orders | `(status = 'CANCELLED') = (cancelled_at IS NOT NULL)` | cancelled without a time |
| orders | `transaction_id` UNIQUE | one transaction paying two orders |
| products | `price >= 0`, `discount BETWEEN 0 AND 100`, `stock_quantity >= 0`, `name <> ''` | the same rules as the value objects |
| categories | `category_id <> parent_category_id` (+ ancestor check in `UpdateCategoryCommand`) | a category under itself / a cycle |
| seller_profiles | `user_id` UNIQUE | two shops for one user |
| users | `email` UNIQUE | two accounts for one email |

`order_items` keeps a snapshot (title, price) on purpose: a later price change or archiving a product does not
change past orders.

## How each scenario changes the data
Checked with real requests: every table is snapshotted before and after each step
(`test_data_changes_per_scenario`, trace in [`evidence/task1-data-changes.md`](evidence/task1-data-changes.md)).

| Scenario | Changes |
|---|---|
| log in | `sessions` +row (`expires_at` = now + 2 h) |
| any request with a live session, reads included | `sessions.expires_at` slides (written in its own short transaction, `test_a_read_only_request_still_slides_the_session`) |
| checkout | `orders` +row PENDING_PAYMENT; `order_items` +row (snapshot of name and discounted price); `products.stock_quantity` −qty, `updated_at` |
| payment webhook (no session) | `orders`: PAID, `transaction_id` (unique), `paid_at`, `updated_at` |
| fulfil | `orders`: FULFILLED, `shipped_at`, `tracking_number`, `updated_at` |
| cancel | `orders`: CANCELLED, `cancelled_at`, `updated_at`; `products.stock_quantity` +qty, `updated_at` |
| log out | `sessions.revoked_at` |

