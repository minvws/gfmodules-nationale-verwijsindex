import logging
from typing import Annotated

import gfmodules.logging as gflog
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from nvi import dependencies
from nvi.db.db import Database
from nvi.logging.events import Log
from nvi.services.crypto_service_api_client import CryptoServiceApiClient

logger = logging.getLogger(__name__)
router = APIRouter()


def ok_or_error(value: bool) -> str:
    return "ok" if value else "error"


@router.get(
    "/health",
    summary="Health Check",
    description="health check for all dependent API services and components.",
    status_code=200,
    responses={
        200: {
            "description": "Health check completed (may contain unhealthy components)",
            "content": {
                "application/json": {
                    "examples": {
                        "all_healthy": {
                            "summary": "All services healthy",
                            "value": {
                                "status": "ok",
                                "components": {"database": "ok", "crypto_service_api": "ok"},
                            },
                        },
                    }
                }
            },
        },
        500: {"description": "Unexpected error during health check execution"},
        503: {
            "description": "One or more components are unhealthy",
            "content": {
                "application/json": {
                    "examples": {
                        "some_unhealthy": {
                            "summary": "Some services unhealthy",
                            "value": {
                                "status": "error",
                                "components": {"database": "error", "crypto_service_api": "error"},
                            },
                        },
                    }
                }
            },
        },
    },
    tags=["Health"],
)
def health(
    crypto_client: Annotated[CryptoServiceApiClient, Depends(dependencies.get_crypto_service_api_client)],
    db: Annotated[Database, Depends(dependencies.get_database)],
) -> JSONResponse:
    logger.info("Checking application health")

    components = {
        "database": ok_or_error(db.health_error() is None),
        "crypto_service_api": ok_or_error(crypto_client.is_healthy()),
    }
    healthy = ok_or_error(all(value == "ok" for value in components.values()))
    content = {"status": healthy, "components": components}
    if healthy == "ok":
        return JSONResponse(content=content)
    unhealthy = [name for name, status in components.items() if status != "ok"]
    gflog.emit(
        logger,
        Log.HEALTH_UNHEALTHY,
        "Health check unhealthy",
        fields={
            "component": ",".join(unhealthy),
            "status": "error",
            "error_detail": f"unhealthy components: {', '.join(unhealthy)}",
        },
    )
    return JSONResponse(status_code=503, content=content)
