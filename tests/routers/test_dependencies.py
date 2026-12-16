import pytest
from fastapi import Request

from app.models.auth.data import AuthorizationScope
from app.models.fhir.resources.localization_list.request import (
    LocalizationListParams,
    LocalizationListSearchParams,
    LocalizeSearch,
    OwnRegistrationsSearch,
)
from app.routers.dependencies import (
    authorized_search,
    get_auth_context,
    require_managing_source,
    require_scope,
    require_source_matches_body,
    source_matched_params,
)
from app.services.exceptions import (
    UnauthorizedManagingRequestError,
    UnauthorizedScopeError,
    UnauthorizedSourceError,
)
from tests.conftest import TEST_PSEUDONYM_TOKEN, make_list_resource
from tests.routers.conftest import TEST_SOURCE_ID, make_auth_context


def _request_with_auth(ctx: object) -> Request:
    request = Request({"type": "http", "headers": []})
    request.state.auth = ctx
    return request


def _params(subject: str | None = None, source: str | None = None) -> LocalizationListSearchParams:
    return LocalizationListSearchParams.model_validate({"subject:identifier": subject, "source:identifier": source})


def test_get_auth_context_returns_context_from_request_state() -> None:
    ctx = make_auth_context()
    assert get_auth_context(_request_with_auth(ctx)) is ctx


def test_require_scope_returns_context_when_scope_present() -> None:
    ctx = make_auth_context(scopes=[AuthorizationScope.CREATE])
    dependency = require_scope(AuthorizationScope.CREATE)
    assert dependency(ctx) is ctx


def test_require_scope_raises_when_scope_missing() -> None:
    ctx = make_auth_context(scopes=[AuthorizationScope.READ])
    dependency = require_scope(AuthorizationScope.CREATE)
    with pytest.raises(UnauthorizedScopeError):
        dependency(ctx)


def test_require_managing_source_returns_the_source_id() -> None:
    assert require_managing_source(make_auth_context(source_id="SRC-001")) == "SRC-001"


def test_require_managing_source_raises_when_source_id_missing() -> None:
    with pytest.raises(UnauthorizedManagingRequestError):
        require_managing_source(make_auth_context(source_id=None))


class TestAuthorizedSearch:
    """A subject without a source is a localization query and needs LOCALIZE; anything
    else is an ordinary read and needs READ."""

    @pytest.mark.parametrize("source_id", [TEST_SOURCE_ID, None])
    def test_subject_only_requires_localize_scope(self, source_id: str | None) -> None:
        ctx = make_auth_context(scopes=[AuthorizationScope.LOCALIZE], source_id=source_id)
        search = authorized_search(_params(subject=TEST_PSEUDONYM_TOKEN), ctx)
        assert isinstance(search, LocalizeSearch)

    def test_subject_only_raises_when_localize_scope_missing(self) -> None:
        ctx = make_auth_context(scopes=[AuthorizationScope.READ])
        with pytest.raises(UnauthorizedScopeError):
            authorized_search(_params(subject=TEST_PSEUDONYM_TOKEN), ctx)

    @pytest.mark.parametrize(
        ("subject", "source"),
        [(TEST_PSEUDONYM_TOKEN, TEST_SOURCE_ID), (None, TEST_SOURCE_ID), (None, None)],
        ids=["subject-and-source", "source-only", "empty"],
    )
    def test_own_registrations_require_only_read_scope(self, subject: str | None, source: str | None) -> None:
        ctx = make_auth_context(scopes=[AuthorizationScope.READ])
        search = authorized_search(_params(subject=subject, source=source), ctx)
        assert isinstance(search, OwnRegistrationsSearch)

    def test_requires_read_scope_before_checking_the_source(self) -> None:
        ctx = make_auth_context(scopes=[AuthorizationScope.LOCALIZE])
        with pytest.raises(UnauthorizedScopeError):
            authorized_search(_params(source="SOMEONE-ELSE"), ctx)


class TestRequireSourceMatchesBody:
    def test_returns_context_when_body_source_matches_claims(self) -> None:
        ctx = make_auth_context(source_id=TEST_SOURCE_ID)
        data = make_list_resource(source_id=TEST_SOURCE_ID)
        assert require_source_matches_body(data, ctx) is ctx

    def test_raises_when_body_source_differs_from_claims(self) -> None:
        ctx = make_auth_context(source_id=TEST_SOURCE_ID)
        data = make_list_resource(source_id="SOMEONE-ELSE")
        with pytest.raises(UnauthorizedSourceError):
            require_source_matches_body(data, ctx)

    def test_raises_when_claims_carry_no_source_id(self) -> None:
        ctx = make_auth_context(source_id=None)
        data = make_list_resource(source_id=TEST_SOURCE_ID)
        with pytest.raises(UnauthorizedSourceError):
            require_source_matches_body(data, ctx)


class TestSourceMatchedParams:
    @pytest.mark.parametrize("source", [TEST_SOURCE_ID, None])
    def test_returns_params_for_a_matching_or_omitted_source(self, source: str | None) -> None:
        ctx = make_auth_context(source_id=TEST_SOURCE_ID)
        params = LocalizationListParams.model_validate({"source:identifier": source})
        assert source_matched_params(params, ctx) is params

    @pytest.mark.parametrize("source_id", ["SOMEONE-ELSE", None])
    def test_rejects_a_source_not_in_the_claims(self, source_id: str | None) -> None:
        ctx = make_auth_context(source_id=source_id)
        params = LocalizationListParams.model_validate({"source:identifier": TEST_SOURCE_ID})
        with pytest.raises(UnauthorizedSourceError):
            source_matched_params(params, ctx)
