# Architecture

Built from the code (imports between modules, the mapping, the commands); every arrow below exists in
`src/marketplace`. Rules that keep it so are enforced by `tests/architecture` (lefthook + CI).

## Modules and how they depend on each other

- `users` gives every module the current user (`IdProvider`, session in a cookie);
- `catalog` checks the category and the product's owner through `sellers`;
- `orders` takes price, name and stock from `catalog` (rows locked), the right to ship from `sellers`;
- only the `PaymentProvider` port (HMAC-signed webhook) moves an order to paid.

Writes are `*Command` (frozen `*Request` → sum type of outcomes, `match` in presentation); reads are `*Query` →
`TypedDict` (CQRS).

```mermaid
flowchart LR
    subgraph users["users"]
        U[register / log in / log out]
        S[(sessions)]
    end
    subgraph sellers["sellers"]
        SH[open / update shop]
        CS[CurrentShopQuery]
    end
    subgraph catalog["catalog"]
        P[products]
        C[categories]
    end
    subgraph orders["orders + payments"]
        O[checkout / cancel / fulfil]
        PAY[ConfirmPayment]
        ST[stats queries]
    end
    ID{{IdProvider: session cookie -> user id}}
    PP{{PaymentProvider port: HMAC-signed webhook}}

    S --> ID
    ID --> SH & P & C & O & ST
    P -->|category exists?| C
    P -->|owner = my shop| SH
    O -->|price, title, stock, row locks| P
    O -->|who ships = seller of the lines| SH
    ST --> CS
    PP --> PAY
    PAY -->|PendingPayment -> Paid| O
```

- `users` gives every other module the signed-in user through `IdProvider`; no session → 401 from the global handler.
- `catalog` and `sellers` own the data `orders` reads at checkout; `orders` never trusts a client price.
- Only the payment provider (signature checked over the raw body) can move an order to `Paid`.

## Layers inside a module

```mermaid
flowchart TB
    PR["presentation/web: FastAPI routes<br/>JSON → value objects → *Request; match on outcome → HTTP / problem+json"]
    AP["application: *Command (writes) · *Query (reads → TypedDict via json_object)"]
    DO["domain: entities, value objects, sum types, repository ports"]
    IN["infrastructure: SQLAlchemy imperative mapping, repositories, TypeDecorators, HMAC provider, session cookie;<br/>memory/: the static-data prototype (same ports, *Query subclasses)"]
    MA["main: DI (dishka; storage chosen by MARKETPLACE_STORAGE), config, logging.json, global exception handler"]
    LIB["packages/password-hashing (library): Protocols HashAlgorithm, BlockingRunner; AsyncPasswordHasher;<br/>adapters ExecutorRunner, BcryptAlgorithm — knows nothing of marketplace"]
    PR --> AP --> DO
    IN -.implements ports of.-> DO
    AP -->|"*Query only: tables for reads (CQRS)"| IN
    IN -->|"hasher.py adapts the PasswordHasher port"| LIB
    MA --> PR & AP & IN
    MA -->|"wires it: thread pool, bcrypt cost (adr/0019)"| LIB
```

| Layer | May raise | Returns |
|---|---|---|
| value objects | `InvalidValue` → 422 | — |
| commands | `AppException` only for the global handler (401 no session, …) | union of frozen dataclasses (`Paid \| NotPayable \| …`) |
| queries | `AppException` (403 not a seller) | `TypedDict` / `list[...]` / `... \| None` |

## Order life cycle (sum type on one table)

```mermaid
stateDiagram-v2
    [*] --> Draft: checkout builds it (never stored)
    Draft --> PendingPayment: submit (≥ 1 line, stock reserved)
    PendingPayment --> Paid: provider webhook, exact total, unique transaction
    PendingPayment --> Cancelled: buyer cancels, stock returned
    Paid --> Fulfilled: seller of the lines ships
    Cancelled --> [*]
    Fulfilled --> [*]
```

Each state is its own class (`PendingPaymentOrder`, `PaidOrder(transaction_id, paid_at)`, …): a transition a
state does not have is a mypy error; `OrderRepository.save` writes the new state over the row; CHECK
constraints refuse rows no state can describe.

## Main flows

### Checkout

```mermaid
sequenceDiagram
    actor B as Buyer
    participant W as POST /orders/checkout
    participant C as CheckoutOrderCommand
    participant P as ProductRepository
    participant R as OrderRepository
    B->>W: [{product_id, quantity}]
    W->>C: CheckoutOrderRequest(Quantity…)
    C->>P: lock_by_ids (SELECT … FOR UPDATE, id order)
    P-->>C: products
    C->>C: DraftOrder.add_item(price = sale price, title) · take_from_stock
    C->>R: add(PendingPaymentOrder)
    C-->>W: CheckedOut(order_id)
    W-->>B: 201 {id}
```

### Payment (only the provider)

```mermaid
sequenceDiagram
    participant PV as Payment provider
    participant W as POST /payments/webhook
    participant C as ConfirmPaymentCommand
    participant R as OrderRepository
    PV->>W: body + X-Payment-Signature
    W->>C: ConfirmPaymentRequest(raw body, signature)
    C->>C: verify HMAC (else 401) · parse Money
    C->>R: by_id(for_update)
    alt PendingPaymentOrder and amount == total
        C->>R: save(PaidOrder)
        W-->>PV: 204
    else same transaction already recorded
        W-->>PV: 204 (idempotent)
    else wrong amount / other state / transaction used elsewhere
        W-->>PV: 409 problem+json
    end
```

### Fulfil and cancel

```mermaid
sequenceDiagram
    actor S as Seller
    actor B as Buyer
    participant F as FulfillOrderCommand
    participant X as CancelOrderCommand
    participant R as OrderRepository
    S->>F: order_id, tracking?
    F->>R: by_id
    alt PaidOrder and caller sells its lines
        F->>R: save(FulfilledOrder)
    else not the seller / missing
        F-->>S: 404 (same answer)
    end
    B->>X: order_id
    X->>R: by_id(for_update)
    alt Draft / PendingPayment and own order
        X->>R: save(CancelledOrder) · return stock
    else paid / shipped / cancelled
        X-->>B: 409 not cancellable
    end
```

What each step writes to the database is traced by `test_data_changes_per_scenario`
(`docs/evidence/task1-data-changes.md`).

## Static-data prototype (`MARKETPLACE_STORAGE=memory`, ADR 0010)
The in-memory adapters behind the same ports; these details were chosen by the AI and reviewed in the Task 2 PR:
- an APP-scoped `MemoryStore` seeded with static data (`seed.py`: two users, a shop, a category tree, three products);
- a REQUEST-scoped unit of work that hands out private copies and writes back only changed rows on `commit()`, so a
  refused command changes nothing, as a rolled-back transaction would;
- one `asyncio.Lock` held from `lock_by_ids` / `by_id(for_update=True)` until commit, standing in for
  `SELECT … FOR UPDATE`;
- the database's three unique keys (email, one shop per user, transaction id) checked on `commit()`: a lost
  check-then-write race raises `UniqueViolation` and writes nothing, as the unique index does (`f76f8b4`);
- the read side is subclasses of the SQL `*Query` classes, which dishka provides for the same types (`main/di/storage.py`).
