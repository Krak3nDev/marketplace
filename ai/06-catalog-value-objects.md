# 06 — Catalog: value objects, typed outcomes, CQRS reads

## My prompt (spelling corrected)
> [quoting the AI: "Product.discount is still an int; making the discount a Product field type is part of the catalog rewrite (ProductName, StockQuantity, rule 7 for its use cases)"] Да, зарефачь, не спрашивай у меня разрешения.

## Acceptance criteria
1. Every Product / Category field is a validated value: `ProductName`, `ProductDescription | None`,
   `Money`, `DiscountPercent`, `StockQuantity`, `CategoryName` (TypeDecorators keep the SQL types).
2. Catalog use cases follow rule 7 (`*Command` / `*Query`, request DTOs) and leave `PENDING_USE_CASE_SHAPE`.
3. Expected outcomes are returned and matched: `NotASeller`, `ProductNotFound` (also for someone
   else's product), `CategoryNotFound`, `CategoryCycle`, `CategoryInUse`.
4. Reads are `*Query` with `TypedDict` views (`ProductView`, `CategoryView`).
5. Audit bug 6 fixed: category update exists (`UpdateCategoryCommand`, `PATCH /categories/{id}`),
   category writes need a session.

## Sellers (same rewrite, done to empty the rule-7 exemption list)
- `StoreName`, `ShopText` value objects; seller text columns NOT NULL (migration b4e8a1c9d2f3).
- `OpenShopCommand` takes the user from the session (audit B9: it came from the body) →
  `ShopOpened | AlreadyASeller`; `UpdateShopCommand` → `ShopUpdated | SellerNotFound` (someone else's
  shop looks missing); reads are `GetSellerQuery` / `ListSellersQuery` (`SellerView`).
- Dead code removed: `SellerFactory`, the unrouted `DeleteSeller`, the unused `store_logs` mapping.
- `PENDING_USE_CASE_SHAPE` is gone: rule 7 now covers all of `application/`.
