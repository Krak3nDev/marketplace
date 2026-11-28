# 09 — Task 3: mutation testing

## My prompts (verbatim)
> давай делай логгер с business-process id для задания 2. и плюс делай мутационное тестирование. будет идти

> самое важное я считаю прикладная + доменная логика + некоторые адаптеры инфарструктурные. + auth

## Scope (from my answer)
domain/ and application/ (whole), auth (`application/user`, `infrastructure/session_id_provider.py`,
`infrastructure/hasher.py`, `presentation/web/cookies.py`), adapters where a bug costs money or data
(`infrastructure/payment_provider.py`, `persistence/order_repo.py`, `persistence/types.py`).
Not mutated: `application/common/json_shape.py` (byte-identical copy of my ad-product module).

## How it runs (`make mutation`)
mutmut 3 (fork per mutant, only the tests that cover the mutated function). One PostgreSQL container for all
mutants (`MARKETPLACE_TEST_DB`); excluded from mutation runs: the tests that need a database of their own
(data-change trace, migrations) and the architecture rules (they read the source, and mutmut's trampolines are
not ours). Running the suite twice on one database exposed a test that depended on a fixed email; it is unique now.

## Report
`docs/mutation-report.md` has the score, classifies every survivor as a real gap, equivalent or accepted, and lists
the tests added for the real gaps.

## Result
- **Before:** 896 of 1285 killed (69.7 %); 339 survived, 50 had no covering test.
- **After:** 1232 of 1285 killed (95.9 %), 0 with no covering test. Without the 43 equivalent mutants the score
  is 99.2 %.
- **Real bug-shaped gap:** moving a category to another parent was never checked
  (`parent_category_id = None` survived).
- **Common gaps:**
  - tests asserted the status code only, not the problem detail or the outcome's fields;
  - no test sat exactly on a value-object boundary.

## How the AI worked
- **Triage:** dumped the diff of every survivor with `mutmut show`, grouped them by function and by kind of
  change, then read each group.
- **Checks:** before writing a test, checked whether a mutant can change behaviour at all (e.g. PostgreSQL ignores
  case in `date_trunc`, and `EXISTS` ignores its select list).
- **Proof:** the `ORDER BY` test was confirmed by removing `ORDER BY` by hand and watching the test fail.
