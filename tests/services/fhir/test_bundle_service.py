import logging
from typing import Any, Literal
from uuid import uuid4

import pytest
from gfmodules.logging.testing import assert_event_emitted, capture_records

from app.logging.events import Log
from app.models.auth.context import AuthContext, AuthenticationClaims
from app.models.auth.data import AuthorizationScope
from app.models.fhir.bundle import BundleEntry, EntryRequest, EntryRequestDto
from app.models.fhir.resources.localization_list.request import LocalizationListSearchParams
from app.models.fhir.resources.localization_list.resource import LocalizationList
from app.models.ura import UraNumber
from app.services.exceptions import NotFoundError, PseudonymError, UnauthorizedUraError
from app.services.fhir.bundle import BundleService
from tests.conftest import TEST_PSEUDONYM_TOKEN, make_list_resource

TEST_URA = UraNumber("00000001")
TEST_ORG_NAME = "Test Organization"
TEST_OIN = "00000000000000000001"
TEST_ACTING_ORG_NAME = "client.example.nl"
TEST_SOURCE_ID = "SRC-001"

RESOURCE_ID = uuid4()
QUERY_URL = f"List?subject:identifier={TEST_PSEUDONYM_TOKEN}"
SOURCE_QUERY_URL = f"List?source:identifier={TEST_SOURCE_ID}"
ID_URL = f"List/{RESOURCE_ID}"

ALL_SCOPES = [
    AuthorizationScope.CREATE,
    AuthorizationScope.READ,
    AuthorizationScope.DELETE,
    AuthorizationScope.LOCALIZE,
]


class LocalizationListServiceSpy:
    """
    Stands in for LocalizationListService so we can assert an entry never reaches it when
    the caller lacks the scope for that entry.
    """

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.query_error: Exception | None = None
        self.delete_error: Exception | None = None
        self.delete_by_query_error: Exception | None = None

    def create(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls.append("create")
        return None, True

    def get(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls.append("get")
        return None

    def query(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls.append("query")
        if self.query_error is not None:
            raise self.query_error
        return None

    def delete(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls.append("delete")
        if self.delete_error is not None:
            raise self.delete_error
        return None

    def delete_by_query(self, *_args: Any, **_kwargs: Any) -> Any:
        self.calls.append("delete_by_query")
        if self.delete_by_query_error is not None:
            raise self.delete_by_query_error
        return None, 200


@pytest.fixture()
def service() -> LocalizationListServiceSpy:
    return LocalizationListServiceSpy()


@pytest.fixture()
def bundle_service(service: LocalizationListServiceSpy) -> BundleService:
    return BundleService(service)  # type: ignore[arg-type]


HttpMethod = Literal["POST", "DELETE", "GET", "PUT"]


def make_entry(method: HttpMethod, url: str, resource: LocalizationList | None = None) -> BundleEntry[Any]:
    return BundleEntry(request=EntryRequest(method=method, url=url), resource=resource)


def make_ctx(scopes: list[AuthorizationScope], source_id: str | None = TEST_SOURCE_ID) -> AuthContext:
    return AuthContext(
        claims=AuthenticationClaims(
            ura_number=TEST_URA,
            organization_name=TEST_ORG_NAME,
            oin=TEST_OIN,
            acting_organization_name=TEST_ACTING_ORG_NAME,
            source_id=source_id,
        ),
        scope=scopes,
        audience="nvi.service",
    )


def process(
    bundle_service: BundleService,
    entry: BundleEntry[Any],
    scopes: list[AuthorizationScope],
    index: int = 0,
    source_id: str | None = TEST_SOURCE_ID,
) -> BundleEntry[Any]:
    return bundle_service.process_entry(
        ctx=make_ctx(scopes, source_id=source_id),
        entry=entry,
        index=index,
    )


def test_get_query_validation_needs_only_the_resolved_url() -> None:
    query = BundleService._validated_query("GET", EntryRequestDto.from_url("List"))

    assert isinstance(query, LocalizationListSearchParams)
    assert query.empty()
    assert query.count is None
    assert query.offset == 0


class TestRequiredScope:
    @pytest.mark.parametrize(
        ("method", "url", "required"),
        [
            ("POST", "List", AuthorizationScope.CREATE),
            ("GET", ID_URL, AuthorizationScope.READ),
            ("GET", QUERY_URL, AuthorizationScope.LOCALIZE),
            ("DELETE", ID_URL, AuthorizationScope.DELETE),
            ("DELETE", QUERY_URL, AuthorizationScope.DELETE),
            ("DELETE", "List", AuthorizationScope.DELETE),
            ("DELETE", "List?source:identifier=", AuthorizationScope.DELETE),
        ],
    )
    def test_denies_entry_without_required_scope(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        url: str,
        required: AuthorizationScope,
    ) -> None:
        scopes = [s for s in ALL_SCOPES if s != required]

        result = process(bundle_service, make_entry(method, url), scopes)

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    @pytest.mark.parametrize(
        ("method", "url", "required", "expected_call"),
        [
            ("GET", ID_URL, AuthorizationScope.READ, "get"),
            ("GET", QUERY_URL, AuthorizationScope.LOCALIZE, "query"),
            ("DELETE", ID_URL, AuthorizationScope.DELETE, "delete"),
            ("DELETE", QUERY_URL, AuthorizationScope.DELETE, "delete_by_query"),
        ],
    )
    def test_allows_entry_with_required_scope(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        url: str,
        required: AuthorizationScope,
        expected_call: str,
    ) -> None:
        process(bundle_service, make_entry(method, url), [required])

        assert service.calls == [expected_call]

    def test_read_scope_does_not_grant_search(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        result = process(bundle_service, make_entry("GET", QUERY_URL), [AuthorizationScope.READ])

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    @pytest.mark.parametrize(
        ("url", "required"),
        [
            ("List", AuthorizationScope.READ),
            ("/List", AuthorizationScope.READ),
            ("List?", AuthorizationScope.READ),
            ("/List?", AuthorizationScope.READ),
            ("List?unsupported=", AuthorizationScope.READ),
            ("List?_count=", AuthorizationScope.READ),
            ("List?_offset=", AuthorizationScope.READ),
            ("List?unsupported", AuthorizationScope.READ),
            ("List?_count", AuthorizationScope.READ),
            ("List?_offset", AuthorizationScope.READ),
            ("List?source:identifier=", AuthorizationScope.READ),
            ("List?subject:identifier=", AuthorizationScope.READ),
            (QUERY_URL, AuthorizationScope.LOCALIZE),
            (SOURCE_QUERY_URL, AuthorizationScope.READ),
            (f"{QUERY_URL}&source:identifier={TEST_SOURCE_ID}", AuthorizationScope.READ),
        ],
    )
    def test_search_scope_follows_what_is_searched_for(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        url: str,
        required: AuthorizationScope,
    ) -> None:
        allowed = process(bundle_service, make_entry("GET", url), [required])

        assert service.calls == ["query"]

        service.calls.clear()
        denied = process(bundle_service, make_entry("GET", url), [s for s in ALL_SCOPES if s != required])

        assert allowed.response is not None
        assert allowed.response.status == "200"
        assert denied.response is not None
        assert denied.response.status == "403"
        assert service.calls == []

    @pytest.mark.parametrize(
        "url",
        [
            "List?unsupported=1",
            "List?_count=many",
            "List?_count=0",
            "List?_offset=-1",
        ],
    )
    def test_unparseable_search_params_are_invalid_before_the_scope_check(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        url: str,
    ) -> None:
        # Mirrors the standalone List query route, which rejects invalid params with 422 for any scope.
        result = process(bundle_service, make_entry("GET", url), [AuthorizationScope.READ])

        assert result.response is not None
        assert result.response.status == "422"
        assert service.calls == []

    def test_localize_scope_does_not_grant_read_by_id(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        result = process(bundle_service, make_entry("GET", ID_URL), [AuthorizationScope.LOCALIZE])

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    def test_empty_scope_denies_every_entry(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        entries: list[tuple[HttpMethod, str]] = [
            ("POST", "List"),
            ("GET", "List"),
            ("GET", ID_URL),
            ("GET", QUERY_URL),
            ("DELETE", ID_URL),
            ("DELETE", "List"),
        ]
        for method, url in entries:
            result = process(bundle_service, make_entry(method, url), [])

            assert result.response is not None
            assert result.response.status == "403"

        assert service.calls == []

    @pytest.mark.parametrize(
        "url",
        [
            "List",
            "/List",
            "List?",
            "/List?",
            "List?source:identifier=",
            "List?subject:identifier=",
            "List?source:identifier",
            "List?_count=",
            "List?_offset=",
            "List?unsupported=",
        ],
    )
    def test_delete_without_parameters_preserves_validation_response(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        url: str,
    ) -> None:
        result = process(bundle_service, make_entry("DELETE", url), [AuthorizationScope.DELETE])

        assert result.response is not None
        assert result.response.status == "422"
        assert service.calls == []

    def test_unsupported_method_stays_unsupported(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        result = process(bundle_service, make_entry("PUT", ID_URL), ALL_SCOPES)

        assert result.response is not None
        assert result.response.status == "405"
        assert result.response.outcome is not None
        assert "not supported" in str(result.response.outcome.model_dump())
        assert service.calls == []

    def test_denial_is_per_entry(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        """An entry the caller may not perform must not block the entries it may."""
        allowed = process(bundle_service, make_entry("GET", ID_URL), [AuthorizationScope.READ], index=0)
        denied = process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.READ], index=1)

        assert denied.response is not None
        assert denied.response.status == "403"
        assert allowed.response is not None
        assert allowed.response.status != "403"
        assert service.calls == ["get"]

    def test_denial_message_names_the_entry_and_scope(
        self,
        bundle_service: BundleService,
    ) -> None:
        result = process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.READ], index=3)

        assert result.response is not None
        assert result.response.outcome is not None
        message = str(result.response.outcome.model_dump())
        assert "Bundle.entry.3" in message
        assert AuthorizationScope.DELETE.value in message


class TestManagingRequest:
    """
    Managing operations need a source_id, mirroring `POST /fhir/List` and `DELETE /fhir/List`.
    """

    @pytest.mark.parametrize(
        ("method", "url", "required"),
        [
            ("POST", "List", AuthorizationScope.CREATE),
            ("DELETE", QUERY_URL, AuthorizationScope.DELETE),
            ("DELETE", ID_URL, AuthorizationScope.DELETE),
            ("DELETE", "List", AuthorizationScope.DELETE),
            ("DELETE", "List?source:identifier=", AuthorizationScope.DELETE),
            ("DELETE", "List?subject:identifier=", AuthorizationScope.DELETE),
        ],
    )
    def test_denies_managing_entry_without_source_id(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        url: str,
        required: AuthorizationScope,
    ) -> None:
        result = process(bundle_service, make_entry(method, url), [required], source_id=None)

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    @pytest.mark.parametrize(
        ("method", "url", "required", "expected_call"),
        [
            ("GET", ID_URL, AuthorizationScope.READ, "get"),
            ("GET", QUERY_URL, AuthorizationScope.LOCALIZE, "query"),
        ],
    )
    def test_non_managing_entry_does_not_need_source_id(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        url: str,
        required: AuthorizationScope,
        expected_call: str,
    ) -> None:
        process(bundle_service, make_entry(method, url), [required], source_id=None)

        assert service.calls == [expected_call]

    def test_managing_entry_proceeds_with_source_id(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        process(bundle_service, make_entry("DELETE", QUERY_URL), [AuthorizationScope.DELETE])

        assert service.calls == ["delete_by_query"]

    def test_scope_is_checked_before_source_id(
        self,
        bundle_service: BundleService,
    ) -> None:
        """A caller missing both should hear about the scope, not the source_id."""
        result = process(bundle_service, make_entry("POST", "List"), [], source_id=None)

        assert result.response is not None
        assert result.response.outcome is not None
        message = str(result.response.outcome.model_dump())
        assert AuthorizationScope.CREATE.value in message
        assert "source_id" not in message

    def test_denial_message_names_the_entry_and_source_id(
        self,
        bundle_service: BundleService,
    ) -> None:
        result = process(
            bundle_service,
            make_entry("POST", "List"),
            [AuthorizationScope.CREATE],
            index=2,
            source_id=None,
        )

        assert result.response is not None
        assert result.response.outcome is not None
        message = str(result.response.outcome.model_dump())
        assert "Bundle.entry.2" in message
        assert "source_id" in message


class TestDeleteErrorMapping:
    """
    Service errors during a DELETE entry must map to the entry status of the matching
    standalone route, not a blanket 500.
    """

    @pytest.mark.parametrize(
        ("error", "expected_status", "expected_code"),
        [
            (NotFoundError(), "404", "not-found"),
            (UnauthorizedUraError(), "403", "security"),
        ],
    )
    def test_delete_by_id_error_maps_to_entry_status(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        error: Exception,
        expected_status: str,
        expected_code: str,
    ) -> None:
        service.delete_error = error

        result = process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.DELETE], index=1)

        assert result.response is not None
        assert result.response.status == expected_status
        assert result.response.outcome is not None
        assert result.response.outcome.issue[0].code == expected_code
        message = str(result.response.outcome.model_dump())
        assert "Bundle.entry.1" in message
        assert str(error) in message

    @pytest.mark.parametrize(
        ("error", "expected_status", "expected_code"),
        [
            (NotFoundError(), "404", "not-found"),
            (PseudonymError(), "422", "invalid"),
        ],
    )
    def test_delete_by_query_error_maps_to_entry_status(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        error: Exception,
        expected_status: str,
        expected_code: str,
    ) -> None:
        service.delete_by_query_error = error

        result = process(bundle_service, make_entry("DELETE", QUERY_URL), [AuthorizationScope.DELETE], index=1)

        assert result.response is not None
        assert result.response.status == expected_status
        assert result.response.outcome is not None
        assert result.response.outcome.issue[0].code == expected_code
        message = str(result.response.outcome.model_dump())
        assert "Bundle.entry.1" in message
        assert str(error) in message

    def test_unexpected_error_maps_to_500_without_leaking_its_message(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        service.delete_error = RuntimeError("internal detail that must not leak")

        result = process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.DELETE], index=1)

        assert result.response is not None
        assert result.response.status == "500"
        assert result.response.outcome is not None
        assert result.response.outcome.issue[0].code == "exception"
        message = str(result.response.outcome.model_dump())
        assert "Bundle.entry.1" in message
        assert "internal detail" not in message


class TestEntrySuccessMessage:
    @pytest.mark.parametrize(
        ("url", "scope", "expected_message"),
        [
            (QUERY_URL, AuthorizationScope.LOCALIZE, "Localized successfully"),
            (SOURCE_QUERY_URL, AuthorizationScope.READ, "Search has been performed successfully"),
        ],
    )
    def test_search_entry_reports_what_was_searched(
        self,
        bundle_service: BundleService,
        url: str,
        scope: AuthorizationScope,
        expected_message: str,
    ) -> None:
        result = process(bundle_service, make_entry("GET", url), [scope])

        assert result.response is not None
        assert result.response.status == "200"
        assert result.response.outcome is not None
        assert result.response.outcome.issue[0].details is not None
        assert result.response.outcome.issue[0].details.text == expected_message


def _event_ids(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.event_id for r in caplog.records if hasattr(r, "event_id")]


class TestEntryFailureLogging:
    def test_unexpected_error_is_logged_as_an_unhandled_exception(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        service.delete_error = RuntimeError("boom")

        with capture_records() as records:
            process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.DELETE])

        entry = assert_event_emitted(records, Log.SYS_UNHANDLED_EXCEPTION, exception_type="RuntimeError")
        assert [e.record for e in records if e.record.exc_info is not None] == [entry.record]

    def test_expected_error_is_logged_without_a_traceback(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        service.delete_error = NotFoundError()

        with caplog.at_level(logging.INFO):
            process(bundle_service, make_entry("DELETE", ID_URL), [AuthorizationScope.DELETE])

        assert "Record not found" in caplog.text
        assert all(r.exc_info is None for r in caplog.records)
        assert all(r.levelno < logging.WARNING for r in caplog.records)

    def test_expected_localization_outcome_logs_no_failure_event(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        service.query_error = NotFoundError()

        with caplog.at_level(logging.INFO):
            process(bundle_service, make_entry("GET", QUERY_URL), [AuthorizationScope.LOCALIZE])

        assert _event_ids(caplog) == []

    def test_failed_own_query_is_not_a_localization_failure(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        service.query_error = PseudonymError()
        own_query_url = f"{QUERY_URL}&source:identifier={TEST_SOURCE_ID}"

        with caplog.at_level(logging.INFO):
            process(bundle_service, make_entry("GET", own_query_url), [AuthorizationScope.READ])

        assert _event_ids(caplog) == [Log.INVALID_REQUEST.event_id]

    def test_failed_delete_by_query_is_not_a_localization_failure(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        service.delete_by_query_error = PseudonymError()

        with caplog.at_level(logging.INFO):
            process(bundle_service, make_entry("DELETE", QUERY_URL), [AuthorizationScope.DELETE])

        assert _event_ids(caplog) == [Log.INVALID_REQUEST.event_id]


class TestSourceMatch:
    def test_denies_a_post_naming_another_source(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        entry = make_entry("POST", "List", make_list_resource(source_id="SRC-999"))

        result = process(bundle_service, entry, [AuthorizationScope.CREATE])

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    def test_rejects_a_post_naming_a_source_on_another_system(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        resource = make_list_resource()
        resource.source.identifier.system = "urn:wrong"

        result = process(bundle_service, make_entry("POST", "List", resource), [AuthorizationScope.CREATE])

        assert result.response is not None
        assert result.response.status == "400"
        assert service.calls == []

    def test_allows_a_post_naming_the_callers_own_source(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        entry = make_entry("POST", "List", make_list_resource(source_id=TEST_SOURCE_ID))

        process(bundle_service, entry, [AuthorizationScope.CREATE])

        assert service.calls == ["create"]

    @pytest.mark.parametrize(
        ("method", "required"),
        [
            ("GET", AuthorizationScope.READ),
            ("DELETE", AuthorizationScope.DELETE),
        ],
    )
    def test_denies_a_query_naming_another_source(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        required: AuthorizationScope,
    ) -> None:
        result = process(bundle_service, make_entry(method, "List?source:identifier=SRC-999"), [required])

        assert result.response is not None
        assert result.response.status == "403"
        assert service.calls == []

    @pytest.mark.parametrize(
        ("method", "required", "expected_call"),
        [
            ("GET", AuthorizationScope.READ, "query"),
            ("DELETE", AuthorizationScope.DELETE, "delete_by_query"),
        ],
    )
    def test_allows_a_query_naming_the_callers_own_source(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
        method: HttpMethod,
        required: AuthorizationScope,
        expected_call: str,
    ) -> None:
        process(bundle_service, make_entry(method, f"List?source:identifier={TEST_SOURCE_ID}"), [required])

        assert service.calls == [expected_call]

    def test_a_localization_search_names_no_source_and_is_unguarded(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        process(bundle_service, make_entry("GET", QUERY_URL), [AuthorizationScope.LOCALIZE], source_id=None)

        assert service.calls == ["query"]

    def test_scope_is_checked_before_the_source(
        self,
        bundle_service: BundleService,
        service: LocalizationListServiceSpy,
    ) -> None:
        """A caller missing both should hear about the scope, not the source."""
        result = process(bundle_service, make_entry("GET", "List?source:identifier=SRC-999"), [])

        assert result.response is not None
        assert result.response.outcome is not None
        message = str(result.response.outcome.model_dump())
        assert AuthorizationScope.READ.value in message
        assert "source does not match" not in message
        assert service.calls == []
