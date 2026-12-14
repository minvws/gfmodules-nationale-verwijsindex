from collections.abc import Callable
from typing import Annotated

from fastapi import Body, Depends, Query, Request

from app.models.auth.context import AuthContext
from app.models.auth.data import AuthorizationScope
from app.models.fhir.resources.localization_list.request import (
    ListSearch,
    LocalizationListParams,
    LocalizationListSearchParams,
)
from app.models.fhir.resources.localization_list.resource import LocalizationList
from app.services.auth.auth_context import AuthContextService


def get_auth_context(request: Request) -> AuthContext:
    ctx: AuthContext = request.state.auth
    return ctx


def require_scope(scope: AuthorizationScope) -> Callable[..., AuthContext]:
    def dependency(ctx: Annotated[AuthContext, Depends(get_auth_context)]) -> AuthContext:
        AuthContextService.assert_scope(ctx, scope)
        return ctx

    return dependency


def require_managing_source(ctx: Annotated[AuthContext, Depends(get_auth_context)]) -> str:
    return AuthContextService.require_managing_source(ctx)


def require_source_matches_body(
    # NOTE: this parameter's name and type must stay identical to the body parameter of
    # the route that depends on it. FastAPI merges body parameters across the dependency
    # tree by name, so renaming either side turns one body into two embedded fields and
    # every request fails with 422 - a runtime break that mypy cannot see.
    data: Annotated[LocalizationList, Body(media_type="application/fhir+json")],
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> AuthContext:
    return AuthContextService.assert_source_matches(ctx, data.get_device())


def authorized_search(
    params: Annotated[LocalizationListSearchParams, Query()],
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> ListSearch:
    return AuthContextService.authorize_search(ctx, params)


def source_matched_params(
    params: Annotated[LocalizationListParams, Query()],
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
) -> LocalizationListParams:
    AuthContextService.assert_source_matches(ctx, params.source)
    return params
