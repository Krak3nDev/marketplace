# py-spy profile: final-profile

Event loop thread (MainThread), 6572 samples at 100 Hz: waiting in select() (idle: waiting for the network or the database) 5005 = 76.2 %, running Python/C code 1567 = 23.8 %.

## Where the busy samples go (by area, the first matching frame from the leaf)

| area | samples | % of busy |
|---|---|---|
| psycopg driver | 361 | 23.0 |
| SQLAlchemy core/ORM | 312 | 19.9 |
| asyncio | 301 | 19.2 |
| logging (SQL and app lines) | 199 | 12.7 |
| FastAPI / Starlette routing | 174 | 11.1 |
| uvicorn / h11 HTTP | 104 | 6.6 |
| dishka DI | 65 | 4.1 |
| other | 41 | 2.6 |
| JSON (response / json_shape decode) | 10 | 0.6 |

## Top 25 functions, inclusive (% of busy samples with the function on the stack)

| function | % |
|---|---|
| `__call__ (starlette/middleware/errors.py:164)` | 41.5 |
| `__call__ (starlette/applications.py:107)` | 41.0 |
| `__call__ (fastapi/applications.py:1139)` | 41.0 |
| `__call__ (uvicorn/middleware/proxy_headers.py:60)` | 40.8 |
| `run_asgi (uvicorn/protocols/http/h11_impl.py:403)` | 40.4 |
| `__call__ (asgi_correlation_id/middleware.py:100)` | 40.1 |
| `__call__ (marketplace/main/web_errors.py:163)` | 39.9 |
| `__call__ (starlette/middleware/cors.py:85)` | 39.7 |
| `wrapped_app (starlette/_exception_handler.py:42)` | 39.5 |
| `__call__ (dishka/integrations/starlette.py:68)` | 38.7 |
| `__call__ (starlette/middleware/exceptions.py:63)` | 38.5 |
| `__call__ (starlette/routing.py:716)` | 37.8 |
| `__call__ (fastapi/middleware/asyncexitstack.py:18)` | 37.7 |
| `app (fastapi/routing.py:120)` | 37.3 |
| `app (starlette/routing.py:736)` | 37.0 |
| `handle (starlette/routing.py:290)` | 36.9 |
| `app (fastapi/routing.py:106)` | 27.8 |
| `run_endpoint_function (fastapi/routing.py:316)` | 24.3 |
| `app (fastapi/routing.py:430)` | 24.3 |
| `auto_injected_func (dishka/integrations/base.py:175)` | 23.4 |
| `wait (psycopg/connection_async.py:518)` | 21.3 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:196)` | 20.8 |
| `execute (sqlalchemy/ext/asyncio/session.py:449)` | 17.1 |
| `execute (psycopg/cursor_async.py:113)` | 16.4 |
| `scalars (sqlalchemy/ext/asyncio/session.py:562)` | 15.9 |

## Top 15 leaf functions (self time, % of busy samples)

| function | % |
|---|---|
| `_execute_send (psycopg/_cursor_base.py:448)` | 6.4 |
| `write (asyncio/selector_events.py:1075)` | 6.2 |
| `emit (logging/__init__.py:1163)` | 5.9 |
| `_exec_command (psycopg/_connection_base.py:476)` | 5.2 |
| `_execute_send (psycopg/_cursor_base.py:458)` | 2.7 |
| `_run (asyncio/events.py:88)` | 2.3 |
| `thread (1): MainThread` | 2.0 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:203)` | 1.3 |
| `dump (psycopg/_queries.py:103)` | 1.0 |
| `_exec_command (psycopg/_connection_base.py:480)` | 0.8 |
| `__getitem__ (starlette/datastructures.py:549)` | 0.8 |
| `_add_reader (asyncio/selector_events.py:278)` | 0.7 |
| `wait_async (psycopg/waiting.py:155)` | 0.6 |
| `validate_python (pydantic/type_adapter.py:441)` | 0.6 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:190)` | 0.6 |

Other threads (busy leaves, samples): `verify (password_hashing/bcrypt_algorithm.py:30)` 2324, `hash (password_hashing/bcrypt_algorithm.py:27)` 554, `_call_soon (asyncio/base_events.py:819)` 4, `_write_to_self (asyncio/selector_events.py:152)` 2, `_invoke_callbacks (concurrent/futures/_base.py:340)` 1
