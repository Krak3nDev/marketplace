# py-spy profile: baseline-profile

Event loop thread (MainThread), 6640 samples at 100 Hz: waiting in select() (idle: waiting for the network or the database) 2948 = 44.4 %, running Python/C code 3692 = 55.6 %.

## Where the busy samples go (by area, the first matching frame from the leaf)

| area | samples | % of busy |
|---|---|---|
| password hashing (bcrypt) | 2615 | 70.8 |
| psycopg driver | 357 | 9.7 |
| SQLAlchemy core/ORM | 221 | 6.0 |
| asyncio | 133 | 3.6 |
| FastAPI / Starlette routing | 119 | 3.2 |
| logging (SQL and app lines) | 95 | 2.6 |
| uvicorn / h11 HTTP | 62 | 1.7 |
| dishka DI | 44 | 1.2 |
| other | 34 | 0.9 |
| JSON (response / json_shape decode) | 12 | 0.3 |

## Top 25 functions, inclusive (% of busy samples with the function on the stack)

| function | % |
|---|---|
| `wrapped_app (starlette/_exception_handler.py:42)` | 83.1 |
| `__call__ (starlette/middleware/exceptions.py:63)` | 82.8 |
| `__call__ (starlette/middleware/errors.py:164)` | 82.7 |
| `__call__ (marketplace/main/web_errors.py:163)` | 82.7 |
| `__call__ (dishka/integrations/starlette.py:68)` | 82.7 |
| `app (fastapi/routing.py:120)` | 82.7 |
| `__call__ (starlette/applications.py:107)` | 82.6 |
| `__call__ (starlette/middleware/cors.py:85)` | 82.6 |
| `__call__ (asgi_correlation_id/middleware.py:100)` | 82.5 |
| `handle (starlette/routing.py:290)` | 82.5 |
| `__call__ (fastapi/applications.py:1139)` | 82.5 |
| `__call__ (starlette/routing.py:716)` | 82.5 |
| `app (starlette/routing.py:736)` | 82.5 |
| `__call__ (uvicorn/middleware/proxy_headers.py:60)` | 82.4 |
| `__call__ (fastapi/middleware/asyncexitstack.py:18)` | 82.3 |
| `run_asgi (uvicorn/protocols/http/h11_impl.py:403)` | 82.3 |
| `app (fastapi/routing.py:106)` | 80.9 |
| `run_endpoint_function (fastapi/routing.py:316)` | 80.0 |
| `app (fastapi/routing.py:430)` | 79.9 |
| `auto_injected_func (dishka/integrations/base.py:175)` | 79.8 |
| `login (marketplace/presentation/web/auth.py:29)` | 57.3 |
| `execute (marketplace/application/user/log_in.py:53)` | 57.1 |
| `verify (marketplace/infrastructure/hasher.py:14)` | 57.1 |
| `register_user (marketplace/presentation/web/user.py:30)` | 13.8 |
| `execute (marketplace/application/user/register.py:48)` | 13.7 |

## Top 15 leaf functions (self time, % of busy samples)

| function | % |
|---|---|
| `verify (marketplace/infrastructure/hasher.py:14)` | 57.1 |
| `hash (marketplace/infrastructure/hasher.py:11)` | 13.7 |
| `_execute_send (psycopg/_cursor_base.py:448)` | 3.4 |
| `_connect_gen (psycopg/_connection_base.py:441)` | 2.3 |
| `emit (logging/__init__.py:1163)` | 1.2 |
| `_exec_command (psycopg/_connection_base.py:476)` | 1.2 |
| `write (asyncio/selector_events.py:1075)` | 1.1 |
| `thread (1): MainThread` | 0.8 |
| `_execute_send (psycopg/_cursor_base.py:458)` | 0.5 |
| `greenlet_spawn (sqlalchemy/util/_concurrency_py3k.py:203)` | 0.4 |
| `wrap_app_handling_exceptions (starlette/_exception_handler.py:23)` | 0.3 |
| `wrapped_app (starlette/_exception_handler.py:31)` | 0.3 |
| `await_only (sqlalchemy/util/_concurrency_py3k.py:132)` | 0.2 |
| `validate_python (pydantic/type_adapter.py:441)` | 0.2 |
| `_exec_command (psycopg/_connection_base.py:480)` | 0.2 |

Other threads (busy leaves, samples): `getaddrinfo (socket.py:978)` 31, `run (concurrent/futures/thread.py:65)` 1, `_write_to_self (asyncio/selector_events.py:152)` 1
