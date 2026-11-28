# Mutation testing report

Tool: mutmut 3.9 · run with `make mutation` (≈4 min on 10 cores) · raw list of survivors:
[`docs/evidence/mutation-survivors.txt`](evidence/mutation-survivors.txt).

## Scope

What I consider most important: application and domain logic, auth, and the adapters where a bug costs money or
data.

| Mutated | Why |
|---|---|
| `domain/` (all) | invariants, value objects, order states |
| `application/` (all) | use cases and read models |
| `infrastructure/session_id_provider.py`, `infrastructure/hasher.py`, `presentation/web/cookies.py` | auth |
| `infrastructure/payment_provider.py` | HMAC check of "payment succeeded" |
| `infrastructure/persistence/order_repo.py`, `persistence/types.py` | order state writes, value objects ↔ columns |

Not mutated: `application/common/json_shape.py`, a byte-identical copy of a module from another project of mine.

## Result

| Run | Mutants | Killed | Survived | No covering test | Score (killed / all) |
|---|---|---|---|---|---|
| 1 — before | 1285 | 896 | 339 | 50 | **69.7 %** |
| 2 — tests for the gaps | 1285 | 1210 | 75 | 0 | 94.2 % |
| 3 — final | 1285 | 1232 | 53 | 0 | **95.9 %** |

Of the 53 survivors, 43 are equivalent mutants (no input can tell them from the original).
Excluding those, the score is **1232 / 1242 = 99.2 %**. The other 10 are accepted, with the reason given below.

## What the first run found (real gaps, now tested)

| Gap | Survivors (run 1) | Test added |
|---|---|---|
| No test sat exactly on a value object boundary: `<=` → `<` and `1` → `2` survived for every length or range check | ~45 | `tests/domain/test_value_objects.py`: the extreme accepted value, one step past it, and the error code, for each value object |
| Value-object columns: the NULL branch and the conversion were never exercised directly | 25 | `tests/infrastructure/test_column_types.py`: round trip plus NULL for each `TypeDecorator` |
| Order commands: outcomes were checked by status code only, so `order_id=None` in an outcome survived; dropping `for_update=True` (the row lock on payment and cancel) survived | ~45 | `tests/application/test_order_commands.py`: exact outcome equality and recorded lock flags, using in-memory ports |
| Payment adapter: a string or boolean `order_id` was accepted when `or` → `and`; error messages were never checked | 24 | `tests/infrastructure/test_payment_provider.py`: each rejection with its message, plus a forged and a non-ASCII signature |
| Identity provider: "sign in" vs "session ended" were not told apart; per-request caching was never checked | 17 | `tests/infrastructure/test_session_id_provider.py` |
| Product update: no test changed every field, or used a missing product, a missing category, or a shop-less user | 24 | `test_owner_updates_every_product_field_and_others_cannot` |
| Catalog and seller listing: filters, paging and id order were untested; `ListSellersQuery` and `ListCategoriesQuery` had no covering test at all | 26 | `test_catalog_listing_filters_and_pages`, `test_sellers_and_categories_are_listed_in_id_order`. An UPDATE moves the row to the end of the heap, so the test fails without `ORDER BY` (checked by removing it by hand) |
| Daily revenue: no paid order outside the window, and no second day to sort | 7 | `test_daily_revenue_covers_only_the_window_newest_day_first` |
| Session cookie: `httponly`, `samesite`, `max-age` and `expires` could be dropped | 13 | `test_the_session_cookie_is_http_only_and_same_site` |
| **Category move: `category.parent_category_id = None` survived**. Nothing checked that a new parent was saved | 1 | `test_categories_need_a_session_and_cannot_form_a_cycle` now moves a category and reads it back |
| Problem details: checkout, categories, shops and stats were checked by status only | ~40 | details asserted via `_problem()` in the checkout, category and shop tests, and the 403 on stats |
| Order transitions: cancelling a stored draft, merging lines on submit, shipping with no tracking number, id length limits | ~20 | `tests/domain/test_order.py` |
| Login: the session did not record user agent and IP | 4 | `test_log_in_records_the_client_on_the_session` |
| Saving a state twice in one unit of work (identity map) | 3 | `test_saving_a_state_replaces_the_cached_object_in_the_same_session` |

## Survivors left (53)

### Equivalent: behaviour cannot change (43)

| Count | Where | Why it is equivalent |
|---|---|---|
| 8 | `confirm_payment`, `fulfill_order`, `cancel_order`, `log_out`: `case _: assert_never(...)` removed or given `None` | unreachable: the `match` is exhaustive, and mypy checks it |
| 2 | `order_repo._state`: `TypeError` message | unreachable for the same reason |
| 4 | `checkout_order`: the second "Order must contain at least one item" | unreachable: an empty request returns earlier; the branch only narrows the type |
| 4 | `checkout_order`: `now=None` for `created_at` / `updated_at` / `submit` | the columns have `server_default=CURRENT_TIMESTAMP`, so the stored order is the same |
| 6 | `DomainError`, `BaseNotFound`: default message changed | dead default: every caller passes a message |
| 9 | category / product delete, update and archive: id inside an outcome set to `None` (e.g. `CategoryDeleted(category_id=None)`) | no caller reads these fields; the HTTP layer answers with the id from the path |
| 1 | `log_out`: `if session_id or True` | an empty id finds no session: same outcome, one extra lookup |
| 3 | `daily_revenue`: `date_trunc("DAY")`, `to_char(…, "yyyy-mm-dd")` | PostgreSQL treats these arguments case-insensitively |
| 3 | `daily_revenue`: subquery name changed or removed | the alias is never referenced by name |
| 2 | `daily_revenue`: join condition removed | SQLAlchemy infers the same join from the only foreign key |
| 1 | `daily_revenue`: `paid_at IS NOT NULL` removed | `paid_at >= :since` is already false for NULL |
| 1 | `order_status_stats`: `select(None)` inside `EXISTS` | `EXISTS` ignores the select list |

### Accepted (10)

| Count | Where | Why it is accepted |
|---|---|---|
| 6 | `Password.__repr__`, `PasswordHash.__repr__`: letter case of the class name | cosmetic; the test checks what matters: the secret never appears and `***` does |
| 2 | `SQLOrderRepository.by_id`: `for_update=True` by default; `with_for_update(of=None)` | they take more locks than needed; that only shows up under contention, and the tests are single-session |
| 1 | `daily_revenue`: `paid_at >= since` → `>` | it differs only for an order paid at the exact microsecond of the window edge |
| 1 | `daily_revenue`: `datetime.now(None)` (naive local time) | it shifts the window edge by the machine's UTC offset; the tests run in UTC |

## How it runs

```
make mutation
```

1. Starts one PostgreSQL 16 container on port 55432 and points the tests at it (`MARKETPLACE_TEST_DB`).
2. `mutmut run` runs each mutant in a fork, with only the tests that cover the mutated function.
3. Removes the container and writes the survivors to `docs/evidence/mutation-survivors.txt`.

Excluded from mutation runs: the data-change trace and migration tests, which need a database of their own, and the
architecture rules, which read the source and would flag mutmut's trampolines. `make test` still runs all of them.

Running the suite twice on one shared database exposed a test that depended on a fixed email, and that email is now
unique per run. Inspect one mutant with `uv run mutmut show <name>`.
