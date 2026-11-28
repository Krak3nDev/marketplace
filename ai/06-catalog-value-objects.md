# 06 — Catalog: value objects, typed outcomes, CQRS reads

## My prompt (verbatim)
> [quoting the AI: "Product.discount is still an int; making the discount a Product field type is part of the catalog rewrite (ProductName, StockQuantity, rule 7 for its use cases)"] да зарефачь не спрашивай у меня разрешение

## Acceptance criteria
1. Every Product / Category field is a validated value: `ProductName`, `ProductDescription | None`,
   `Money`, `DiscountPercent`, `StockQuantity`, `CategoryName` (TypeDecorators keep the SQL types).
2. Catalog use cases follow rule 7 (`*Command` / `*Query`, request DTOs) and leave `PENDING_USE_CASE_SHAPE`.
3. Expected outcomes are returned and matched: `NotASeller`, `ProductNotFound` (also for someone
   else's product), `CategoryNotFound`, `CategoryCycle`, `CategoryInUse`.
4. Reads are `*Query` with `TypedDict` views (`ProductView`, `CategoryView`).
5. Audit bug 6 fixed: category update exists (`UpdateCategoryCommand`, `PATCH /categories/{id}`),
   category writes need a session.
