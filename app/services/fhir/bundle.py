import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

import gfmodules.logging as gflog
from pydantic import ValidationError

from app.errors.handlers import log_invalid_request, log_rejected_request, summarize_reason
from app.errors.mapping import DEFAULT_SPEC, UNEXPECTED_ERROR_MESSAGE, spec_for
from app.logging.events import Log
from app.models.auth.context import AuthContext
from app.models.auth.data import AuthorizationScope
from app.models.fhir.bundle import Bundle, BundleEntry, EntryRequestDto, EntryResponse
from app.models.fhir.resources.localization_list.request import (
    LocalizationListParams,
    LocalizationListSearchParams,
    LocalizeSearch,
)
from app.models.fhir.resources.localization_list.resource import LocalizationList
from app.models.ura import UraNumber
from app.services.auth.auth_context import AuthContextService
from app.services.exceptions import (
    InvalidResourceError,
    UnauthorizedError,
    UnauthorizedManagingRequestError,
    UnauthorizedScopeError,
    UnauthorizedSourceError,
)
from app.services.fhir.localization_list import LocalizationListService

logger = logging.getLogger(__name__)


def _error_entry(index: int, reason: str, status: int, code: str) -> BundleEntry[Any]:
    return BundleEntry(response=EntryResponse.make_error_response(f"Bundle.entry.{index}: {reason}", str(status), code))


def _reject_invalid_entry(index: int, reason: str, code: str) -> BundleEntry[Any]:
    log_invalid_request(422, reason)
    return _error_entry(index, reason, 422, code)


def _deny_entry(index: int, error: UnauthorizedError, reason: str) -> BundleEntry[Any]:
    gflog.emit(logger, Log.REFERRAL_ACCESS_DENIED, f"Bundle entry denied: {reason}")
    return _error_entry(index, str(error), 403, "forbidden")


def _entry_for_exception(index: int, exc: Exception) -> BundleEntry[Any]:
    spec = spec_for(exc)
    if spec is DEFAULT_SPEC:
        gflog.emit(
            logger,
            Log.SYS_UNHANDLED_EXCEPTION,
            "Bundle entry action failed",
            fields={"exception_type": type(exc).__name__},
            exc_info=exc,
        )
        reason = UNEXPECTED_ERROR_MESSAGE
    else:
        log_rejected_request(spec.http_status, exc, spec.log_as)
        reason = summarize_reason(exc)
    return _error_entry(index, reason, spec.http_status, spec.fhir_code)


class BundleService:
    def __init__(
        self,
        localization_list_service: LocalizationListService,
    ) -> None:
        self.localization_list_service = localization_list_service

    def process_entry(self, ctx: AuthContext, entry: BundleEntry[Any], index: int) -> BundleEntry[Any]:
        """Report request errors separately from failures while executing the authorized action."""
        try:
            action = self._prepare_entry(ctx, entry, index)
        except ValidationError as exc:
            return self._invalid_query_entry(index, exc)
        except UnauthorizedScopeError as exc:
            return _deny_entry(index, exc, "missing scope")
        except UnauthorizedManagingRequestError as exc:
            return _deny_entry(index, exc, "not a managing request")
        except UnauthorizedSourceError as exc:
            return _deny_entry(index, exc, "source does not match the authenticated source")
        except InvalidResourceError as exc:
            return _entry_for_exception(index, exc)

        if isinstance(action, BundleEntry):
            return action

        # Service failures are not request validation errors.
        try:
            return action()
        except Exception as exc:  # noqa: BLE001
            return _entry_for_exception(index, exc)

    def _prepare_entry(
        self, ctx: AuthContext, entry: BundleEntry[Any], index: int
    ) -> Callable[[], BundleEntry[Any]] | BundleEntry[Any]:
        """Validate and authorize the requested action, or return a rejection for this entry."""
        request = entry.request
        if request is None:
            return _reject_invalid_entry(index, "request is required", "required")

        resolved_url = self.resolve_request_url(request.url, index)
        if isinstance(resolved_url, BundleEntry):
            return resolved_url

        authenticated_ura = ctx.claims.ura_number

        match request.method:
            case "GET":
                return self._prepare_get(ctx, resolved_url, request.url)

            case "POST":
                AuthContextService.assert_scope(ctx, AuthorizationScope.CREATE)
                AuthContextService.require_managing_source(ctx)
                resource = entry.resource
                if resource is None:
                    return _reject_invalid_entry(index, "resource cannot be empty", "required")
                if not isinstance(resource, LocalizationList):
                    return _reject_invalid_entry(index, "invalid List resource", "invalid")
                AuthContextService.assert_source_matches(ctx, resource.get_device())
                return lambda: self._create_entry(resource, authenticated_ura)

            case "DELETE":
                AuthContextService.assert_scope(ctx, AuthorizationScope.DELETE)
                managing_source = AuthContextService.require_managing_source(ctx)
                resource_id = resolved_url.id
                if resource_id is not None:
                    return lambda: self._delete_by_id_entry(resource_id, authenticated_ura, managing_source)

                delete_params = LocalizationListParams.model_validate(resolved_url.params)
                AuthContextService.assert_source_matches(ctx, delete_params.source)
                return lambda: self._delete_by_query_entry(delete_params, authenticated_ura, managing_source)

            case _:
                return BundleEntry(
                    response=EntryResponse.make_error_response(
                        msg=f"Bundle.entry.{index}.request.method {request.method} not supported",
                        status="405",
                        code="not-supported",
                    )
                )

    def _prepare_get(
        self, ctx: AuthContext, target: EntryRequestDto, request_url: str
    ) -> Callable[[], BundleEntry[Any]]:
        ura = ctx.claims.ura_number
        resource_id = target.id
        if resource_id is not None:
            AuthContextService.assert_scope(ctx, AuthorizationScope.READ)
            return lambda: BundleEntry(
                resource=self.localization_list_service.get(resource_id, ura),
                response=EntryResponse.make_good_response("Resource has been retrieved successfully"),
            )

        params = LocalizationListSearchParams.model_validate(target.params or {})
        search = AuthContextService.authorize_search(ctx, params)
        message = (
            "Localized successfully" if isinstance(search, LocalizeSearch) else "Search has been performed successfully"
        )
        return lambda: BundleEntry(
            resource=self.localization_list_service.query(search, ura, request_url=request_url),
            response=EntryResponse.make_good_response(message),
        )

    def _create_entry(self, resource: LocalizationList, authenticated_ura: UraNumber) -> BundleEntry[Any]:
        stored, created = self.localization_list_service.create(resource, authenticated_ura)
        if created:
            response = EntryResponse.make_good_response(msg="Resource has been created successfully", status="201")
        else:
            response = EntryResponse.make_good_response(msg="Resource already exists")
        return BundleEntry(resource=stored, response=response)

    def _delete_by_id_entry(self, resource_id: UUID, authenticated_ura: UraNumber, source: str) -> BundleEntry[Any]:
        outcome = self.localization_list_service.delete(resource_id, authenticated_ura, source)
        return BundleEntry(response=EntryResponse(status="200", outcome=outcome))

    def _delete_by_query_entry(
        self, params: LocalizationListParams, authenticated_ura: UraNumber, source: str
    ) -> BundleEntry[Any]:
        outcome, status_code = self.localization_list_service.delete_by_query(params, authenticated_ura, source)
        return BundleEntry(response=EntryResponse(status=str(status_code), outcome=outcome))

    @staticmethod
    def _invalid_query_entry(index: int, error: ValidationError) -> BundleEntry[Any]:
        missing = all(err["type"] == "missing" for err in error.errors())
        return _reject_invalid_entry(
            index, f"invalid url parameter: {summarize_reason(error)}", "required" if missing else "invalid"
        )

    @staticmethod
    def validate_localization_bundle_structure(bundle: Bundle[Any]) -> bool:
        return len(bundle.entry) > 0

    def resolve_request_url(self, url: str, index: int) -> EntryRequestDto | BundleEntry[LocalizationList]:
        try:
            request_dto = EntryRequestDto.from_url(url)
        except ValueError:
            return _reject_invalid_entry(index, "request.url is malformed", "invalid")

        if request_dto.resource != "List":
            return _reject_invalid_entry(index, "request.url names an unsupported resource", "not-supported")

        if request_dto.id is not None and request_dto.params is not None:
            return _reject_invalid_entry(
                index, "request.url: unsupported url for requested transaction", "not-supported"
            )

        return request_dto
