import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import gfmodules.logging as gflog
import urllib3
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from gfmodules.logging.exceptions import log_unhandled_exception
from gfmodules.logging.middleware import (
    RequestContextMiddleware,
    restore_request_context,
)

from nvi_crypto.config import get_config
from nvi_crypto.logging.events import Log
from nvi_crypto.routers.crypto import router as crypto_router
from nvi_crypto.routers.crypto import test_router as crypto_test_router
from nvi_crypto.routers.default import router as default_router
from nvi_crypto.routers.health import router as health_router
from nvi_crypto.version import VERSION_PATH
from nvi_shared.config import config_path
from nvi_shared.server import read_version, uvicorn_params
from nvi_shared.stats import StatsdMiddleware

logger = logging.getLogger(__name__)


def run() -> None:
    uvicorn.run("nvi_crypto.application:create_fastapi_app", **uvicorn_params(get_config().uvicorn))


def create_fastapi_app() -> FastAPI:
    application_init()
    try:
        return setup_fastapi()
    except Exception as exc:
        gflog.emit(
            logger,
            Log.SYS_UNHANDLED_EXCEPTION,
            "Unhandled exception during application startup",
            fields={"exception_type": type(exc).__name__},
            exc_info=exc,
        )
        raise


def application_init() -> None:
    setup_logging()
    if get_config().app.allow_insecure_requests:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    gflog.install_excepthook(logger)


def setup_logging() -> None:
    config = get_config()
    gflog.configure(config=config.logging, loglevel=config.app.loglevel, catalogue=Log, logger_root="nvi_crypto")


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    config = get_config()
    async with gflog.lifespan_logging(
        logger,
        version=read_version(VERSION_PATH),
        config_path=config_path(),
        started_fields={
            "mock_hsm": config.hsm_api.mock,
            "telemetry_enabled": config.telemetry.enabled,
            "stats_enabled": config.stats.enabled,
            "test_endpoints_enabled": config.app.test_endpoints_enabled,
        },
    ):
        yield


@restore_request_context
def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    log_unhandled_exception(logger, request, exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


def setup_fastapi() -> FastAPI:
    config = get_config()

    fastapi = (
        FastAPI(
            docs_url=config.uvicorn.docs_url,
            redoc_url=config.uvicorn.redoc_url,
            lifespan=_lifespan,
        )
        if config.uvicorn.swagger_enabled
        else FastAPI(docs_url=None, redoc_url=None, lifespan=_lifespan)
    )

    routers = [default_router, health_router, crypto_router]
    if config.app.test_endpoints_enabled:
        routers.append(crypto_test_router)
    for router in routers:
        fastapi.include_router(router)

    if config.stats.enabled:
        fastapi.add_middleware(StatsdMiddleware, module_name=config.stats.module_name or "default")

    fastapi.add_middleware(RequestContextMiddleware)

    fastapi.add_exception_handler(Exception, _unhandled_exception_handler)

    return fastapi
