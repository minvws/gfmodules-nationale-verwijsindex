import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import gfmodules.logging as gflog
import uvicorn
from fastapi import FastAPI, Request, Security
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from gfmodules.logging.exceptions import log_unhandled_exception
from gfmodules.logging.middleware import RequestContextMiddleware, restore_request_context

from nvi_beheer import container
from nvi_beheer.config import get_config
from nvi_beheer.logging.events import Log
from nvi_beheer.routers.clients.certificate import router as client_certificate_router
from nvi_beheer.routers.clients.client import router as client_router
from nvi_beheer.routers.clients.resolve import router as resolve_router
from nvi_beheer.routers.clients.scopes import router as client_scopes_router
from nvi_beheer.routers.clients.source import router as client_source_router
from nvi_beheer.routers.default import router as default_router
from nvi_beheer.routers.errors import install_domain_error_handler
from nvi_beheer.routers.health import router as health_router
from nvi_beheer.routers.organizations.certificate import router as organization_certificate_router
from nvi_beheer.routers.organizations.organization import router as organization_router
from nvi_beheer.routers.organizations.scopes import router as organization_scopes_router
from nvi_beheer.routers.organizations.source import router as organization_source_router
from nvi_beheer.routers.scopes import router as scopes_router
from nvi_beheer.version import VERSION_PATH
from nvi_shared.config import config_path
from nvi_shared.server import read_version, uvicorn_params
from nvi_shared.stats import StatsdMiddleware

logger = logging.getLogger(__name__)


def request_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    # Log only where and why validation failed. Both the rejected input and the message may contain request body
    # data: custom validators (e.g. Oin) echo the offending value in their error message.
    errors = [{"loc": e.get("loc"), "type": e.get("type")} for e in exc.errors()]
    gflog.emit(
        logger,
        Log.REQUEST_REFUSED,
        "Request validation failed",
        fields={"error_reason": "validation_failed", "status_code": 422, "validation_errors": errors},
    )
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(exc.errors())})


def api_key_headers(document_gf_headers: bool) -> list[Any]:
    headers = ["x-gf-act-cn"] if document_gf_headers else []
    return [Security(APIKeyHeader(name=header, scheme_name=header, auto_error=False)) for header in headers]


def run() -> None:
    uvicorn.run("nvi_beheer.application:create_fastapi_app", **uvicorn_params(get_config().uvicorn))


def application_init() -> None:
    setup_logging()
    gflog.install_excepthook(logger)


def create_fastapi_app() -> FastAPI:
    application_init()
    try:
        fastapi = setup_fastapi()
    except Exception as exc:
        gflog.emit(
            logger,
            Log.SYS_UNHANDLED_EXCEPTION,
            "Unhandled exception during application startup",
            fields={"exception_type": type(exc).__name__},
            exc_info=exc,
        )
        raise

    return fastapi


def setup_logging() -> None:
    config = get_config()
    gflog.configure(
        config=config.logging,
        loglevel=config.app.loglevel,
        catalogue=Log,
        logger_root="nvi_beheer",
    )


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with gflog.lifespan_logging(
        logger,
        version=read_version(VERSION_PATH),
        config_path=config_path(),
    ):
        yield


@restore_request_context
def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    log_unhandled_exception(logger, request, exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


def setup_fastapi() -> FastAPI:
    config = get_config()

    swagger_enabled = config.uvicorn.swagger_enabled
    fastapi = FastAPI(
        docs_url=config.uvicorn.docs_url if swagger_enabled else None,
        redoc_url=config.uvicorn.redoc_url if swagger_enabled else None,
        openapi_url="/openapi.json" if swagger_enabled else None,
        title="NVI Beheer API",
        root_path=config.uvicorn.root_path,
        lifespan=_lifespan,
        dependencies=api_key_headers(swagger_enabled and config.uvicorn.document_gf_headers),
    )

    container.configure()

    routers = [
        default_router,
        health_router,
        scopes_router,
        organization_router,
        client_router,
        organization_certificate_router,
        client_certificate_router,
        organization_source_router,
        client_source_router,
        organization_scopes_router,
        client_scopes_router,
        resolve_router,
    ]

    for router in routers:
        fastapi.include_router(router)

    fastapi.add_exception_handler(Exception, _unhandled_exception_handler)
    fastapi.exception_handler(RequestValidationError)(request_validation_exception_handler)
    install_domain_error_handler(fastapi)

    if config.stats.enabled:
        fastapi.add_middleware(StatsdMiddleware, module_name=config.stats.module_name or "default")

    fastapi.add_middleware(RequestContextMiddleware)
    return fastapi
