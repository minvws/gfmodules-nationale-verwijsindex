import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.dependencies import get_bundle_service, get_capability_statement
from app.models.auth.context import AuthContext
from app.models.fhir.bundle import Bundle
from app.models.fhir.resources.localization_list.resource import LocalizationList
from app.models.fhir.resources.operation_outcome.resource import OperationOutcome
from app.models.response import FHIRJSONResponse
from app.routers.dependencies import get_auth_context
from app.services.exceptions import InvalidModelError
from app.services.fhir.bundle import BundleService
from app.utils.load_capability_statement import with_urls

logger = logging.getLogger(__name__)
router = APIRouter(tags=["FHIR"], prefix="/fhir")


@router.post("", response_model_exclude_none=True)
def register(
    data: Bundle[LocalizationList],
    bundle_service: Annotated[BundleService, Depends(get_bundle_service)],
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> Any:
    # Entries are processed independently, so a batch gets a batch-response. Transaction bundles are still
    # accepted for backwards compatibility, but are not atomic and keep their previous response type.
    results_bundle = Bundle[Any](type="batch-response", entry=[]) if data.type == "batch" else Bundle[Any](entry=[])
    valid_bundle = bundle_service.validate_localization_bundle_structure(data)
    if not valid_bundle:
        raise InvalidModelError("Bundle.entry is invalid")
    for i, entry in enumerate(data.entry):
        result = bundle_service.process_entry(
            ctx=ctx,
            entry=entry,
            index=i,
        )
        results_bundle.entry.append(result)
    return results_bundle


@router.get(
    "/metadata",
    status_code=200,
    response_model_exclude_none=True,
    summary="FHIR CapabilityStatement",
    description="Retrieve the FHIR CapabilityStatement for this server.",
    responses={
        200: {
            "description": "Successful retrieval of CapabilityStatement",
            "content": {"application/fhir+json": {}},
        },
        500: {"model": OperationOutcome},
    },
)
def metadata(
    request: Request,
    capability_statement: Annotated[dict[str, Any], Depends(get_capability_statement)],
) -> FHIRJSONResponse:
    """Return the FHIR CapabilityStatement for this server."""
    return FHIRJSONResponse(content=with_urls(capability_statement, str(request.url)))
