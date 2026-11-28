# 00 — Import of the existing Marketplace project

## My prompt (spelling corrected)
> https://github.com/Pasha-Makarenko/Marketplace/tree/develop — возьми этот проект, только забери оттуда лишь мои коммиты, грубо говоря, Krak3nDev. И создай мне один пул-реквест с ними, а я скажу, что исправить: что мне нравится, а что не нравится.

## AI's clarifying questions and my answers (spelling corrected)
- Q: My 2 later commits (auth, orders) depend on Pavlo's code (users, sellers, products) — what to take?
  A: > Взять все 5 + Павла. Если там просто таблицы, то это ок: таблицы + доменная логика.
- Q: Where to open the PR?
  A: > Пока приватный, потом публичный.

## Result
- Private repo, `main` = original MIT `LICENSE` (Pavlo Makarenko).
- Import PR: my 5 commits + Pavlo's `Init users`, `Sellers`, `Products`,
  cherry-picked in original order with original authorship.
