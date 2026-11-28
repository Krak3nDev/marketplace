# 08 — Task 2: logger bound to a business-process id

## My prompts (verbatim)
> давай делай логгер с business-process id для задания 2. и плюс делай мутационное тестирование. будет идти

> [interrupting the AI's first file, which replaced the global LogRecord factory] разве ты правильно делаешь? как это в пайтоне идиоматично делают и разве не через мидлварь? фастапишный.

AI: the idiomatic way is a middleware setting a ContextVar + a logging.Filter; there is a standard library for it
(asgi-correlation-id); the record-factory replacement was non-idiomatic. Options: the library or ~40 lines of our own.

> давай asgi-correlation-id

## Acceptance criteria (from the Task 2 text)
1. Every log line of a request, from any layer, carries the same business-process id — including database operations
   and their result.
2. The id is not threaded through calls by hand.
3. The id is returned in the response (`X-Business-Process-Id`); a usable incoming id is kept, otherwise a new one.
