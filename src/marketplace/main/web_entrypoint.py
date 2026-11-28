import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from asgi_correlation_id import CorrelationIdMiddleware
from dishka import AsyncContainer
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from marketplace.main.business_process import BUSINESS_PROCESS_HEADER, start_business_process
from marketplace.main.config import load_config
from marketplace.main.di.setup import prepare_storage, setup_ioc_container
from marketplace.main.init_routers import init_routers
from marketplace.main.log import setup_logging
from marketplace.main.web_errors import UnexpectedErrorMiddleware, register_exception_handlers

logger = logging.getLogger(__name__)


def create_app(container: AsyncContainer) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        start_business_process()  # the start-up check gets an id of its own, not "-"
        await prepare_storage(container)  # an unreachable database stops the start, not the first request
        yield
        start_business_process()  # and the shutdown another one (uvicorn's own lines around both stay "-")
        logger.info("shutdown: closing the container (database pool / in-memory store)")
        await container.close()

    app = FastAPI(default_response_class=ORJSONResponse, root_path="/api", lifespan=lifespan)

    init_routers(app)
    register_exception_handlers(app)
    setup_logging()

    # middleware added later wraps the earlier one; from the outside in:
    # CorrelationId (the business-process id for every log line) -> CORS -> UnexpectedError (500 problem+json)
    # -> dishka (the request scope, so a failure while closing it is answered too)
    setup_dishka(container=container, app=app)
    app.add_middleware(UnexpectedErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[BUSINESS_PROCESS_HEADER],
    )
    app.add_middleware(CorrelationIdMiddleware, header_name=BUSINESS_PROCESS_HEADER)

    return app


def main() -> FastAPI:
    config = load_config()
    container = setup_ioc_container(config=config)
    app = create_app(container=container)
    return app
