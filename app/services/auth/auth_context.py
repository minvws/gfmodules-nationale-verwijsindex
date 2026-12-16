from app.models.auth.context import AuthContext
from app.models.auth.data import AuthorizationScope
from app.models.fhir.resources.localization_list.request import ListSearch, LocalizationListSearchParams, LocalizeSearch
from app.services.exceptions import UnauthorizedManagingRequestError, UnauthorizedScopeError, UnauthorizedSourceError


class AuthContextService:
    @staticmethod
    def assert_scope(ctx: AuthContext, required_scope: AuthorizationScope) -> None:
        """Require the scope of a validated operation."""
        if required_scope not in ctx.scope:
            raise UnauthorizedScopeError(scopes=ctx.scope, required_scope=required_scope)

    @classmethod
    def authorize_search(cls, ctx: AuthContext, params: LocalizationListSearchParams) -> ListSearch:
        """Return the search authorized for the caller's scope and source."""
        search = params.to_search()
        if isinstance(search, LocalizeSearch):
            cls.assert_scope(ctx, AuthorizationScope.LOCALIZE)
        else:
            cls.assert_scope(ctx, AuthorizationScope.READ)
            cls.assert_source_matches(ctx, search.source)
        return search

    @staticmethod
    def require_managing_source(ctx: AuthContext) -> str:
        """Return the authenticated source or reject a managing request without one."""
        source_id = ctx.claims.source_id
        if source_id is None:
            raise UnauthorizedManagingRequestError()
        return source_id

    @staticmethod
    def assert_source_matches(context: AuthContext, source: str | None) -> AuthContext:
        """A client-supplied source must match the caller's authenticated source."""
        if source is not None and context.claims.source_id != source:
            raise UnauthorizedSourceError()
        return context
