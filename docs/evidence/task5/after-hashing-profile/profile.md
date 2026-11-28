# py-spy profile: after-hashing-profile

Event loop thread (MainThread), 6501 samples at 100 Hz: waiting in select() (idle: waiting for the network or the database) 4282 = 65.9 %, running Python/C code 2219 = 34.1 %.

## Where the busy samples go (by area, the first matching frame from the leaf)

| area | samples | % of busy |
|---|---|---|
| psycopg driver | 669 | 30.1 |
| SQLAlchemy core/ORM | 410 | 18.5 |
| asyncio | 335 | 15.1 |
| logging (SQL and app lines) | 296 | 13.3 |
| FastAPI / Starlette routing | 194 | 8.7 |
| uvicorn / h11 HTTP | 147 | 6.6 |
| dishka DI | 95 | 4.3 |
| other | 59 | 2.7 |
| JSON (response / json_shape decode) | 14 | 0.6 |

## Top 25 functions, inclusive (% of busy samples with the function on the stack)

| function | % |
|---|---|
| `wrapped_app (starlette/_exception_handler.py:42)` | 50.9 |
| `__call__ (starlette/middleware/errors.py:164)` | 49.8 |
| `__call__ (marketplace/main/web_errors.py:163)` | 49.6 |
| `__call__ (starlette/applications.py:107)` | 49.4 |
| `__call__ (starlette/middleware/cors.py:85)` | 49.3 |
| `__call__ (uvicorn/middleware/proxy_headers.py:60)` | 49.2 |
| `__call__ (starlette/routing.py:716)` | 49.2 |
| `app (fastapi/routing.py:120)` | 49.2 |
| `__call__ (fastapi/applications.py:1139)` | 49.1 |
| `__call__ (asgi_correlation_id/middleware.py:100)` | 49.0 |
| `run_asgi (uvicorn/protocols/http/h11_impl.py:403)` | 48.9 |
| `__call__ (dishka/integrations/starlette.py:68)` | 48.9 |
| `__call__ (fastapi/middleware/asyncexitstack.py:18)` | 48.8 |
| `handle (starlette/routing.py:290)` | 48.8 |
| `__call__ (starlette/middleware/exceptions.py:63)` | 48.7 |
| `app (starlette/routing.py:736)` | 48.4 |
| `app (fastapi/routing.py:106)` | 37.4 |
| `run_endpoint_function (fastapi/routing.py:316)` | 35.2 |
| `app (fastapi/routing.py:430)` | 34.8 |
| `auto_injected_func (dishka/integrations/base.py:175)` | 33.6 |
| `wait (psycopg/connection_async.py:518)` | 29.5 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:196)` | 29.2 |
| `execute (psycopg/cursor_async.py:113)` | 25.1 |
| `execute (sqlalchemy/ext/asyncio/session.py:449)` | 24.4 |
| `scalars (sqlalchemy/ext/asyncio/session.py:562)` | 22.5 |

## Top 15 leaf functions (self time, % of busy samples)

| function | % |
|---|---|
| `_execute_send (psycopg/_cursor_base.py:448)` | 10.5 |
| `_exec_command (psycopg/_connection_base.py:476)` | 9.5 |
| `emit (logging/__init__.py:1163)` | 9.0 |
| `write (asyncio/selector_events.py:1075)` | 5.3 |
| `_execute_send (psycopg/_cursor_base.py:458)` | 4.0 |
| `thread (1): MainThread` | 2.1 |
| `_run (asyncio/events.py:88)` | 1.4 |
| `await_only (sqlalchemy/util/_concurrency_py3k.py:132)` | 1.0 |
| `_maybe_prepare_gen (psycopg/_cursor_base.py:311)` | 0.8 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:203)` | 0.7 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:190)` | 0.7 |
| `unregister (selectors.py:368)` | 0.7 |
| `add_reader (asyncio/selector_events.py:357)` | 0.6 |
| `get_origin (typing.py:2344)` | 0.6 |
| `wait_async (psycopg/waiting.py:177)` | 0.6 |

Other threads (busy leaves, samples): `verify (password_hashing/bcrypt_algorithm.py:30)` 2866, `hash (password_hashing/bcrypt_algorithm.py:27)` 1073, `set_running_or_notify_cancel (concurrent/futures/_base.py:520)` 1
