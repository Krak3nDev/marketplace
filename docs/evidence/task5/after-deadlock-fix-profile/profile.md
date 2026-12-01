# py-spy profile: after-deadlock-fix-profile

Event loop thread (MainThread), 6491 samples at 100 Hz: waiting in select() (idle: waiting for the network or the database) 4794 = 73.9 %, running Python/C code 1697 = 26.1 %.

## Where the busy samples go (by area, the first matching frame from the leaf)

| area | samples | % of busy |
|---|---|---|
| psycopg driver | 410 | 24.2 |
| SQLAlchemy core/ORM | 373 | 22.0 |
| asyncio | 342 | 20.2 |
| logging (SQL and app lines) | 189 | 11.1 |
| FastAPI / Starlette routing | 160 | 9.4 |
| uvicorn / h11 HTTP | 100 | 5.9 |
| dishka DI | 62 | 3.7 |
| other | 50 | 2.9 |
| JSON (response / json_shape decode) | 10 | 0.6 |
| password hashing (bcrypt) | 1 | 0.1 |

## Top 25 functions, inclusive (% of busy samples with the function on the stack)

| function | % |
|---|---|
| `wrapped_app (starlette/_exception_handler.py:42)` | 39.4 |
| `__call__ (starlette/routing.py:716)` | 37.9 |
| `handle (starlette/routing.py:290)` | 37.9 |
| `__call__ (starlette/middleware/errors.py:164)` | 37.8 |
| `__call__ (fastapi/applications.py:1139)` | 37.5 |
| `app (fastapi/routing.py:120)` | 37.5 |
| `__call__ (uvicorn/middleware/proxy_headers.py:60)` | 37.5 |
| `__call__ (starlette/applications.py:107)` | 37.5 |
| `app (starlette/routing.py:736)` | 37.5 |
| `__call__ (marketplace/main/web_errors.py:163)` | 37.4 |
| `__call__ (fastapi/middleware/asyncexitstack.py:18)` | 37.4 |
| `run_asgi (uvicorn/protocols/http/h11_impl.py:403)` | 37.3 |
| `__call__ (starlette/middleware/cors.py:85)` | 37.1 |
| `__call__ (asgi_correlation_id/middleware.py:100)` | 37.0 |
| `__call__ (starlette/middleware/exceptions.py:63)` | 36.9 |
| `__call__ (dishka/integrations/starlette.py:68)` | 36.7 |
| `app (fastapi/routing.py:106)` | 26.7 |
| `run_endpoint_function (fastapi/routing.py:316)` | 23.9 |
| `app (fastapi/routing.py:430)` | 23.7 |
| `auto_injected_func (dishka/integrations/base.py:175)` | 23.5 |
| `wait (psycopg/connection_async.py:518)` | 22.2 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:196)` | 20.8 |
| `execute (psycopg/cursor_async.py:113)` | 17.5 |
| `execute (sqlalchemy/orm/session.py:2351)` | 16.5 |
| `execute (sqlalchemy/ext/asyncio/session.py:449)` | 16.3 |

## Top 15 leaf functions (self time, % of busy samples)

| function | % |
|---|---|
| `write (asyncio/selector_events.py:1075)` | 7.2 |
| `_execute_send (psycopg/_cursor_base.py:448)` | 7.1 |
| `emit (logging/__init__.py:1163)` | 6.2 |
| `_exec_command (psycopg/_connection_base.py:476)` | 4.9 |
| `_execute_send (psycopg/_cursor_base.py:458)` | 3.8 |
| `thread (1): MainThread` | 2.2 |
| `_run (asyncio/events.py:88)` | 1.9 |
| `_maybe_prepare_gen (psycopg/_cursor_base.py:311)` | 1.6 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:203)` | 1.1 |
| `_exec_command (psycopg/_connection_base.py:480)` | 0.8 |
| `wait_async (psycopg/waiting.py:177)` | 0.8 |
| `await_only (sqlalchemy/util/_concurrency_py3k.py:132)` | 0.7 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:190)` | 0.7 |
| `__aenter__ (contextlib.py:704)` | 0.6 |
| `add_reader (asyncio/selector_events.py:357)` | 0.6 |

Other threads (busy leaves, samples): `verify (password_hashing/bcrypt_algorithm.py:30)` 2298, `hash (password_hashing/bcrypt_algorithm.py:27)` 563, `_write_to_self (asyncio/selector_events.py:152)` 2, `__init__ (asyncio/events.py:38)` 1
