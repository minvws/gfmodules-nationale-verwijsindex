from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from nvi_shared.features import FeatureInfo
from nvi_shared.loggers import service_logger
from nvi_shared.server import read_version_file

VERSION_MISSING = "Version info could not be loaded."

INDEX_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "API home page with logo and version info",
        "content": {"text/plain": {"example": "Version: 1.0.0\nCommit: abc123def456"}},
    }
}

VERSION_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Version information retrieved successfully",
        "content": {
            "application/json": {
                "example": {
                    "version": "1.0.0",
                    "git_ref": "abc123def456",
                    "features": [{"id": "feature", "title": "Feature", "description": "What the feature does"}],
                }
            }
        },
    },
    404: {
        "description": "Version information file not found",
        "content": {"text/plain": {"example": VERSION_MISSING}},
    },
}


def create_info_router(
    name: str, logo: str, version_path: Path, enabled_features: Callable[[], list[FeatureInfo]]
) -> APIRouter:
    router = APIRouter(tags=["Info"])

    @router.get(
        "/",
        summary=f"{name} Home",
        description=f"Display the {name} welcome page with ASCII logo and version information.",
        response_class=Response,
        responses=INDEX_RESPONSES,
    )
    def index() -> Response:
        version = read_version_file(version_path)
        details = (
            f"Version: {version['version']}\nCommit: {version['git_ref']}"
            if version
            else "No version information found"
        )
        return Response(f"{logo}\n{details}", media_type="text/plain")

    @router.get(
        "/version.json",
        summary="Get Version Info",
        description=(
            "Retrieve detailed version and build information in JSON format, extended with the features "
            "enabled by the configuration of this environment."
        ),
        response_class=Response,
        responses=VERSION_RESPONSES,
    )
    def version_json() -> Response:
        version = read_version_file(version_path)
        if version is None:
            service_logger("info").info(VERSION_MISSING)
            return Response(VERSION_MISSING, status_code=404, media_type="text/plain")
        return JSONResponse({**version, "features": [feature.model_dump() for feature in enabled_features()]})

    return router
