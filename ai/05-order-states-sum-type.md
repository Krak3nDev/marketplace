# 05 — Order states as a sum type (single-table inheritance)

## My prompts (verbatim), in order
> [on the AI's two options: derive state from the row vs. one class per state with a converter] не понял? обьясни ты о чем. мы же ьтаблицу sql мапим на наши доменные сущности и у нас моежт быть какой угодно маппинг. + посмотри докуменатцию алхимии мб там есть sum types

> [on the polymorphic_on / polymorphic_identity sketch] так не понял такой подход не сработает?

> Обычно в SQLAlchemy меняют поле у загруженного объекта, и при commit она сама делает UPDATE. Здесь так не выйдет [...] не понял? это проблема бага алхимии ? посмотри по ишьюс обсуждалось ли это где-то или нет. это ж неудонбо делать через replace ?

> [on the draft: save() + an AST rule for unsaved transitions] покажи драфт код.

> [on `_columns` matching each state and hard-coding statuses] мне единственное что не нравится хардкод статутусов или это ок?

> да делай так. исправь код прямо в этом пре.

## What the AI checked before proposing
- Single-table inheritance works with imperative mapping + dataclasses: `select(Order)` returns the
  right subclass per row (spike on sqlite).
- An instance cannot change its class: adding / merging the next state with the same PK is an
  INSERT (IntegrityError). Not a bug — the identity map keys on class + PK; discussed on the
  SQLAlchemy list for years; the suggested route is an UPDATE of the row. Hence `OrderRepository.save`.
- Without `with_polymorphic="*"` the state columns load lazily → MissingGreenlet under asyncio.

## Acceptance criteria
1. `DraftOrder | PendingPaymentOrder | PaidOrder | FulfilledOrder | CancelledOrder`; a state's data is
   required exactly in that state; transitions return the next state (no in-place mutation).
2. Each status is written once: `STATUS: ClassVar[OrderStatus]` in the domain; the mapping and `save`
   read it from there (no hard-coded statuses or column lists in `save`).
3. DB CHECK constraints refuse the states the types cannot build; a migration converts old rows.
4. AST rule 8: every transition's result reaches `save()` / `add()`.

> [PR comment on `def _money(value: Decimal | int) -> Decimal: ... quantize(...)`] для чего функция _money ? invalid states should not be representable мы разве не пофиксили это?

AI: the order *states* were made types, money was not: `_money` (two copies) and `Product.sale_price`
rounded bare Decimals. Fix: a `Money` value object (non-negative, whole cents, fits Numeric(10, 2),
rounds only in `minus_percent` for discounts) stored through a `MoneyType` TypeDecorator.

> [on Money's two open points: minus_percent(int) and times(int)] да делай DiscountPercent и Quantity

AI: `Quantity` (1..2_147_483_647, the Integer column) and `DiscountPercent` (0..100);
`Money.times(Quantity)`, `Money.minus(DiscountPercent)`; order lines store `Quantity` via
`QuantityType`. `Product.discount` stays an int in the catalog for now and is wrapped in
`sale_price` (catalog value objects come with the catalog rewrite).
