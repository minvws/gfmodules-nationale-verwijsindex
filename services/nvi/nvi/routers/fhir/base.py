import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from nvi.dependencies import get_bundle_service, get_capability_statement
from nvi.models.auth.context import AuthContext
from nvi.models.fhir.bundle import Bundle
from nvi.models.fhir.resources.localization_list.resource import LocalizationList
from nvi.models.fhir.resources.operation_outcome.resource import OperationOutcome
from nvi.models.response import FHIRJSONResponse
from nvi.routers.dependencies import get_auth_context
from nvi.services.exceptions import InvalidModelError
from nvi.services.fhir.bundle import BundleService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["FHIR"], prefix="/fhir")


@router.post("", response_model_exclude_none=True)
def register(
    data: Bundle[LocalizationList],
    bundle_service: Annotated[BundleService, Depends(get_bundle_service)],
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> Any:
    results_bundle = Bundle[Any](entry=[])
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
    capability_statement: Annotated[dict[str, Any], Depends(get_capability_statement)],
) -> FHIRJSONResponse:
    """Return the FHIR CapabilityStatement for this server."""
    return FHIRJSONResponse(content=capability_statement)
