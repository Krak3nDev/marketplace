# 00 — Import of the existing Marketplace project

## My prompt (lightly edited)
> https://github.com/Pasha-Makarenko/Marketplace/tree/develop — возьми из этого проекта только мои коммиты (автор Krak3nDev) и создай с ними один пул-реквест. Я скажу, что мне нравится, а что исправить.

## AI's clarifying questions and my answers (lightly edited)
- Q: My 2 later commits (auth, orders) depend on Pavlo's code (users, sellers, products) — what to take?
  A: > Взять все 5 и коммиты Павла. Если там таблицы и доменная логика — это ок.
- Q: Where to open the PR?
  A: > Пока приватный, потом публичный.

## Result
- Private repo, `main` = original MIT `LICENSE` (Pavlo Makarenko).
- Import PR: my 5 commits + Pavlo's `Init users`, `Sellers`, `Products`,
  cherry-picked in original order with original authorship.
