# 00 — Import of the existing Marketplace project

## My prompt (verbatim)
> https://github.com/Pasha-Makarenko/Marketplace/tree/develop возьми этот проект только забери от туда коммиты только мои. грубо говоря krak3n dev. и создай мне 1 пулреквест с ними и я скажу что исправить что мне нравится, чон е нравится

## AI's clarifying questions and my answers (verbatim)
- Q: My 2 later commits (auth, orders) depend on Pavlo's code (users, sellers, products) — what to take?
  A: > взять все 5 + павла. если там просто таблицы - то это ок. таблицы + доменная логика
- Q: Where to open the PR?
  A: > пока рпиватный, потом публичный

## Result
- Private repo, `main` = original MIT `LICENSE` (Pavlo Makarenko).
- Import PR: my 5 commits + Pavlo's `Init users`, `Sellers`, `Products`,
  cherry-picked in original order with original authorship.
