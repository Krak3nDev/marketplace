from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from asgi_correlation_id import CorrelationIdMiddleware
from dishka import AsyncContainer
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from marketplace.main.config import load_config
from marketplace.main.di.setup import prepare_storage, setup_ioc_container
from marketplace.main.init_routers import init_routers
from marketplace.main.log import setup_logging
from marketplace.main.web_errors import register_exception_handlers

BUSINESS_PROCESS_HEADER = "X-Business-Process-Id"


def create_app(container: AsyncContainer) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await prepare_storage(container)  # an unreachable database stops the start, not the first request
        yield
        await container.close()

    app = FastAPI(default_response_class=ORJSONResponse, root_path="/api", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[BUSINESS_PROCESS_HEADER],
    )
    # added last = outermost: every log line of the request, down to SQL, carries this id (logging.json filter)
    app.add_middleware(CorrelationIdMiddleware, header_name=BUSINESS_PROCESS_HEADER)

    init_routers(app)
    register_exception_handlers(app)
    setup_logging()

    setup_dishka(container=container, app=app)

    return app


def main() -> FastAPI:
    config = load_config()
    container = setup_ioc_container(config=config)
    app = create_app(container=container)
    return app
