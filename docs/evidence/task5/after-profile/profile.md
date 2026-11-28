# py-spy profile: after-profile

Event loop thread (MainThread), 6423 samples at 100 Hz: waiting in select() (idle: waiting for the network or the database) 3222 = 50.2 %, running Python/C code 3201 = 49.8 %.

## Where the busy samples go (by area, the first matching frame from the leaf)

| area | samples | % of busy |
|---|---|---|
| psycopg driver | 953 | 29.8 |
| SQLAlchemy core/ORM | 661 | 20.6 |
| logging (SQL and app lines) | 599 | 18.7 |
| asyncio | 425 | 13.3 |
| FastAPI / Starlette routing | 234 | 7.3 |
| uvicorn / h11 HTTP | 138 | 4.3 |
| dishka DI | 90 | 2.8 |
| other | 71 | 2.2 |
| JSON (response / json_shape decode) | 30 | 0.9 |

## Top 25 functions, inclusive (% of busy samples with the function on the stack)

| function | % |
|---|---|
| `wrapped_app (starlette/_exception_handler.py:42)` | 46.4 |
| `__call__ (starlette/middleware/errors.py:164)` | 45.6 |
| `__call__ (marketplace/main/web_errors.py:163)` | 45.6 |
| `__call__ (asgi_correlation_id/middleware.py:100)` | 45.4 |
| `__call__ (starlette/middleware/cors.py:85)` | 45.3 |
| `__call__ (starlette/routing.py:716)` | 45.2 |
| `__call__ (starlette/applications.py:107)` | 45.2 |
| `app (fastapi/routing.py:120)` | 45.1 |
| `handle (starlette/routing.py:290)` | 45.0 |
| `__call__ (fastapi/middleware/asyncexitstack.py:18)` | 45.0 |
| `__call__ (fastapi/applications.py:1139)` | 44.9 |
| `__call__ (uvicorn/middleware/proxy_headers.py:60)` | 44.9 |
| `__call__ (starlette/middleware/exceptions.py:63)` | 44.8 |
| `run_asgi (uvicorn/protocols/http/h11_impl.py:403)` | 44.8 |
| `app (starlette/routing.py:736)` | 44.7 |
| `__call__ (dishka/integrations/starlette.py:68)` | 44.5 |
| `app (fastapi/routing.py:106)` | 35.6 |
| `run_endpoint_function (fastapi/routing.py:316)` | 32.8 |
| `app (fastapi/routing.py:430)` | 32.6 |
| `auto_injected_func (dishka/integrations/base.py:175)` | 32.4 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:196)` | 30.1 |
| `wait (psycopg/connection_async.py:518)` | 28.2 |
| `execute (psycopg/cursor_async.py:113)` | 23.6 |
| `execute (sqlalchemy/ext/asyncio/session.py:449)` | 23.1 |
| `scalars (sqlalchemy/ext/asyncio/session.py:562)` | 20.2 |

## Top 15 leaf functions (self time, % of busy samples)

| function | % |
|---|---|
| `emit (logging/__init__.py:1163)` | 12.5 |
| `_execute_send (psycopg/_cursor_base.py:448)` | 8.6 |
| `_execute_send (psycopg/_cursor_base.py:458)` | 6.2 |
| `_exec_command (psycopg/_connection_base.py:476)` | 5.9 |
| `write (asyncio/selector_events.py:1075)` | 3.9 |
| `thread (1): MainThread` | 1.8 |
| `_connect_gen (psycopg/_connection_base.py:441)` | 1.7 |
| `_maybe_prepare_gen (psycopg/_cursor_base.py:311)` | 1.2 |
| `_run (asyncio/events.py:88)` | 1.0 |
| `execute (sqlalchemy/orm/session.py:2291)` | 0.8 |
| `get_key (selectors.py:192)` | 0.6 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:203)` | 0.6 |
| `_trans_ctx_check (sqlalchemy/engine/util.py:106)` | 0.6 |
| `timeout (asyncio/timeouts.py:146)` | 0.6 |
| `await_only (sqlalchemy/util/_concurrency_py3k.py:132)` | 0.6 |

Other threads (busy leaves, samples): `verify (password_hashing/bcrypt_algorithm.py:30)` 3776, `hash (password_hashing/bcrypt_algorithm.py:27)` 1320, `getaddrinfo (socket.py:978)` 21, `_write_to_self (asyncio/selector_events.py:152)` 8, `_call_soon (asyncio/base_events.py:819)` 1
