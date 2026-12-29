from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from nvi_beheer.container import get_organization_source_service
from nvi_beheer.logging.context import organization_in_context
from nvi_beheer.models.source import Source, SourceCreate, SourceQueryParams, SourceUpdateRequest
from nvi_beheer.services.source.organization_source import OrganizationSourceService

router = APIRouter(
    prefix="/organizations/{organization_id}/source",
    dependencies=[Depends(organization_in_context)],
    tags=["Organization Sources"],
)


@router.post("", response_model=Source)
def register(
    organization_id: UUID,
    body: SourceCreate,
    service: Annotated[OrganizationSourceService, Depends(get_organization_source_service)],
) -> Any:
    return service.create_one(organization_id, body)


@router.get("", response_model=list[Source])
def get_many(
    organization_id: UUID,
    params: Annotated[SourceQueryParams, Query()],
    service: Annotated[OrganizationSourceService, Depends(get_organization_source_service)],
) -> Any:
    return service.get_many(organization_id, params)


@router.get("/{id}", response_model=Source)
def get_one(
    organization_id: UUID,
    id: UUID,
    service: Annotated[OrganizationSourceService, Depends(get_organization_source_service)],
) -> Any:
    return service.get_one(organization_id, id)


@router.put("/{id}")
def update_one(
    organization_id: UUID,
    id: UUID,
    body: SourceUpdateRequest,
    service: Annotated[OrganizationSourceService, Depends(get_organization_source_service)],
) -> Any:
    return service.update_one(organization_id, id, body)


@router.delete("/{id}")
def delete_one(
    organization_id: UUID,
    id: UUID,
    service: Annotated[OrganizationSourceService, Depends(get_organization_source_service)],
) -> Any:
    return service.delete_one(organization_id, id)
