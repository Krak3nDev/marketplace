# Mutation testing report

Tool: mutmut 3.9 (`adr/0011-mutation-testing-mutmut.md`) · run with `make mutation` (about 2–4 min here).
**Final numbers measured on commit `19839a2`** (same code and tests as `d16f4c9`), which contains Task 1, Task 2 (the logger, the static-data
prototype, the race fixes) and Task 3. `make mutation` writes only the raw list of survivors,
[`docs/evidence/mutation-survivors.txt`](evidence/mutation-survivors.txt); this report is written by hand from that
list and `uv run mutmut show <mutant>`.

**Terms.**
- **Killed:** some test fails on the mutant.
- **Real gap:** a test could tell the mutant apart, but none did. Every real gap found has been closed.
- **Equivalent:** no input allowed by the types (strict mypy) and the database schema can tell the mutant
  from the original. If a test *could* kill it, it is not equivalent.
- **Accepted:** a test could kill it, but the difference is deliberately left unchecked, for the reason given.

## Scope

My scope: «Самое важное, по-моему, — прикладная и доменная логика, часть инфраструктурных адаптеров и auth».

| Mutated | Why |
|---|---|
| `domain/` (all) | invariants, value objects, order states |
| `application/` (all) | use cases and read models |
| `infrastructure/session_id_provider.py`, `infrastructure/hasher.py`, `presentation/web/cookies.py` | auth |
| `infrastructure/payment_provider.py` | HMAC check of "payment succeeded" |
| `infrastructure/persistence/order_repo.py`, `persistence/types.py` | order state writes, value objects ↔ columns |

Not mutated: `application/common/json_shape.py`, a byte-identical copy of a module from another project of mine.

## Result

| Run | Commit | Mutants | Killed | Survived | No test | Score (killed / all) | Reproducible? |
|---|---|---|---|---|---|---|---|
| 1 — before the new tests | (none, see below) | 1285 | 896 | 339 | 50 | **69.7 %** | no: raw list kept as evidence |
| 2 — tests for the gaps, in progress | (none) | 1285 | 1210 | 75 | 0 | 94.2 % | no: intermediate state, never committed |
| 3 — first report | `c11173b` | 1285 | 1232 | 53 | 0 | 95.9 % | not re-run in this pass; run 4, on a descendant with the same tests, left the survivors file byte-identical |
| 4 — after merging Task 1 | `cd31fec` | 1286 | 1233 | 53 | 0 | 95.9 % | yes |
| 5 — before merging Task 2 | `6402d4e` | 1279 | 1245 | 34 | 0 | 97.3 % | yes |
| 6 — Task 2 merged | `865e4d5` | 1311 | 1266 | 45 | 0 | 96.6 % | measured once: 11 new survivors, the log lines of pay, fulfil and cancel (no test read them) |
| 7 — log lines tested | `b63c6e3` | 1311 | 1277 | 34 | 0 | 97.4 % | measured once (see the note on run 9) |
| 8 — Task 2 race fixes merged | `4848437` | 1320 | 1279 | 39 | 2 | 96.9 % | measured once: the `UniqueViolation` branch untested; `by_transaction_id` observable only on an unpayable order |
| 9 — first run on `d16f4c9` | `d16f4c9` | 1320 | 1286 | 34 | 0 | 97.4 % | **no**: an equivalent mutant (`CancelOrderCommand` 14) was counted as killed |
| 10 — **final** | **`19839a2`** | **1320** | **1285** | **35** | 0 | **97.3 %** | yes: two full runs by the reviewer and this one agree; mutant 14 alone survived 6 of 6 |

Of the 35 survivors, 25 are equivalent and 10 are accepted; no real gap is left. Excluding the equivalent ones,
the score is **1285 / 1295 = 99.2 %**.

**Run 9 was off by one.** `CancelOrderCommand` 14 removes `case _: assert_never(order)`, which no input reaches,
yet that run marked it killed: some test must have failed for another reason during that mutant (a flaky failure on
the shared database is the likely cause; it was not found). The reviewer's two full runs and six runs of that mutant
alone, and run 10, all give 35 survivors. Runs 6–8 were measured once each and were not re-verified. Each row below lists mutant numbers that can be checked against the
evidence file: 25 + 10 = 35 = `grep -c survived docs/evidence/mutation-survivors.txt`.

**Run 1 cannot be regenerated from a commit.** The mutmut config and the first tests written for its gaps
landed together in `c11173b`, so no commit has the config without those tests. Run 1 used that config against
the tests of `c11173b^`; the source under test is the same in both commits (`c11173b` changes only tests and
config). Its full `mutmut results` output is committed unchanged as
[`docs/evidence/mutation-survivors-run1.txt`](evidence/mutation-survivors-run1.txt): 339 `survived` +
50 `no tests` = 389 lines. Killed = 1285 − 339 − 50 = 896, as the console summary of that run reported.

Run 4 has one mutant more and the same 53 survivors, which is consistent with the one-line session-expiry write
that Task 1 added to `session_id_provider.py` (not checked mutant by mutant). Run 5 has 7 fewer
mutants because the unused default messages of `DomainError` and `BaseNotFound` were removed (`c75b321`).

## What the first run found (real gaps, closed in `c11173b`)

The counts marked "~" were made by grouping survivors by function; the exact list is in the run 1 evidence file.
The rows add up to about 294 of the 336 mutants closed between run 1 (389) and run 3 (53); the other ~42 are
small groups of one to three mutants in the same functions (mostly messages and outcome fields), not itemised here.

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

The three gaps closest to real bugs are in [`tasks/task3/audit.md`](../tasks/task3/audit.md).

## Mislabelled as "equivalent" in the first report (fixed in this pass)

The first report called 19 survivors equivalent although an input tells each of them apart, and gave a wrong
reason for a 20th (the last row below). Its
equivalent table also added up to 44, not the stated 43: the `date_trunc` / `to_char` row covers 2 mutants, not 3.
In this pass the *input* was fixed: each mutant got a killing test, or its dead code was removed.

| Count | Mutants | Why it was not equivalent | Now |
|---|---|---|---|
| 9 | `UpdateCategoryCommand` 14, 22; `DeleteCategoryCommand` 4, 6, 8; `ArchiveProductCommand` 10, 11; `UpdateProductCommand` 10, 26: an id inside an outcome set to `None` | the outcome is the command's result. The HTTP layer happens to answer with the path id, but a direct call sees `None` | killed: `tests/application/test_catalog_commands.py` (`ae5fdd1`) |
| 6 | `DomainError.__init__` 6–8, `BaseNotFound.__init__` 1–3: default message changed | the defaults were dead code, and a caller without a message would have seen the change | defaults removed, message required; `tests/domain/test_exceptions.py` (`c75b321`) |
| 3 | `CheckoutOrderCommand` 11 (`now = None`), 16 (`created_at=None`), 50 (`submit(now=None)`) | the database's `server_default` hid it over HTTP, but the order object had no time | killed: `tests/application/test_checkout_command.py` (`ae5fdd1`) |
| 1 | `LogOutCommand` 3: `if session_id or True` | an empty id reached the repository (an extra lookup) | killed: the fake records lookups, `test_log_out_revokes_only_a_live_session` (`ae5fdd1`) |
| 1 | `CheckoutOrderCommand` 17: draft `updated_at=None` | the old reason ("server default") was wrong | **still equivalent**, for the reason in the table below |

## Survivors left (35)

### Equivalent (25)

| Count | Mutants | Why no allowed input can tell them apart |
|---|---|---|
| 8 | `ConfirmPaymentCommand` 17, 55; `FulfillOrderCommand` 20, 38; `CancelOrderCommand` 14, 35; `LogOutCommand` 10, 13: `case _: assert_never(...)` removed or given `None` | the `match` covers every member of a closed union and mypy checks that it is exhaustive, so no value of the declared type reaches `case _` |
| 2 | `order_repo._state` 3, 4: the `TypeError` message | only the five states can reach it. With the mapping loaded, `Order` is `polymorphic_abstract` (constructing one raises `InvalidRequestError`), and an unmapped subclass cannot be constructed at all (checked by hand: no `_sa_instance_state`) |
| 4 | `CheckoutOrderCommand` 51–54: the second "Order must contain at least one item" | unreachable: an empty request returns earlier, and a non-empty one adds a line or raises before `submit`. The branch only narrows the type |
| 1 | `CheckoutOrderCommand` 17: the draft's `updated_at=None` | the draft is never stored. `submit` builds the pending order with `updated_at=now` and drops the draft's value |
| 2 | `DailyRevenueQuery` 20 (`date_trunc("DAY")`), 76 (`to_char(…, "yyyy-mm-dd")`) | PostgreSQL reads the field name and these numeric patterns case-insensitively |
| 3 | `DailyRevenueQuery` 22, 58, 59: subquery name `None`, `"XXdailyXX"`, `"DAILY"` | the alias is used only through the SQLAlchemy object, never by name |
| 2 | `DailyRevenueQuery` 50, 52: the join condition removed | SQLAlchemy infers the same `ON` from the only foreign key, `order_items.order_id → orders` |
| 1 | `DailyRevenueQuery` 27: `paid_at IS NOT NULL` removed | `paid_at >= :since` is already not true for a NULL `paid_at` |
| 1 | `OrderStatusStatsQuery` 15: `select(None)` inside `EXISTS` | `EXISTS` ignores the select list |
| 1 | `SQLOrderRepository.by_id` 12: `with_for_update(of=None)` | the statement selects from `orders` only (the lines load in a separate query), so `FOR UPDATE` and `FOR UPDATE OF orders` lock the same rows (an earlier version of this report called it accepted, "more locks than needed": wrong) |

### Accepted (10)

| Count | Mutants | Why it is accepted |
|---|---|---|
| 6 | `Password.__repr__` 1–3, `PasswordHash.__repr__` 1–3: case of the class name | cosmetic; the test checks what matters, that the secret never appears and `***` does |
| 1 | `SQLOrderRepository.by_id` 1: `for_update=True` by default | every caller in `src` passes `for_update` explicitly (pay, cancel and fulfil `True`), so the default is used only by tests reading an order back, in one session at a time, where an extra row lock changes nothing observable. A dead default: making the argument required would remove the mutant |
| 1 | `SQLOrderRepository.save` 9: `unique_keys_checked(None)` | reached only when a concurrent payment takes the same transaction id between the check and the UPDATE; `tests/integration/test_unique_races.py` forces that race, but it starts a database of its own and is outside mutation runs |
| 1 | `DailyRevenueQuery` 54: `paid_at >= since` → `>` | differs only for an order paid at the exact microsecond of the window edge, which the query computes from the clock |
| 1 | `DailyRevenueQuery` 12: `datetime.now(None)` (naive local time) | **not equivalent**: on a machine outside UTC (+02:00 here) it moves the window edge by the offset, so an order paid within that many hours of the 30-day edge flips in or out. Accepted because killing it needs a test that changes the process time zone (on a UTC host, CI included, the mutant behaves the same); the code passes an aware UTC time |

## How it runs

```
make mutation        # optional: MUTATION_DB=<container name> MUTATION_PORT=<port>
```

1. Starts one PostgreSQL 16 container, waits for it, and migrates it once with `alembic upgrade head`.
2. `mutmut run` runs each mutant in a fork, with only the tests that cover the mutated function. The tests use
   the shared database (`MARKETPLACE_TEST_DB`) instead of starting their own.
3. Removes the container and writes the survivors to `docs/evidence/mutation-survivors.txt`.

Skipped in mutation runs, but still run by `make test`:
- the data-change trace and the migration tests, which need a database of their own;
- the architecture rules, which read the source and would flag mutmut's trampolines;
- the e2e tests, whose server process runs the unmutated code and so cannot kill anything;
- modules marked `own_db` (Task 2's logging, statement-count, race and outage tests, `make run` targets), which
  start a database or a process of their own and would do so for every mutant.

Running the suite twice on one shared database exposed a test that depended on a fixed email, and that email is
now unique per run. To inspect one mutant, run `uv run mutmut show <name>`.
