from typing import Any
from unittest.mock import Mock

import pytest
from fastapi import Request

from app.models.auth.data import AuthorizationScope
from app.models.auth.headers import AuthHeaders
from app.models.ura import UraNumber


@pytest.fixture
def auth_headers_dict(ura_number: UraNumber) -> dict[str, Any]:
    return {
        "oin": "oin123",
        "acting_organization_name": "client.example.nl",
        "source_id": "source123",
        "ura": ura_number.value,
        "audience": "audience",
        "scope": [AuthorizationScope.READ],
        "cert_type": "oin",
        "organization_name": "Test Organization",
    }


@pytest.fixture()
def auth_headers(ura_number: UraNumber) -> AuthHeaders:
    return AuthHeaders(
        oin="oin123",
        acting_organization_name="client.example.nl",
        source_id="source123",
        ura=ura_number.value,
        audience="audience",
        scope=[AuthorizationScope.READ],
        cert_type="oin",
        organization_name="Test Organization",
    )


@pytest.fixture()
def header_data(ura_number: UraNumber) -> dict[str, Any]:
    return {
        "x-gf-act-sub": "oin123",
        "x-gf-act-cn": "client.example.nl",
        "x-gf-source-id": "source123",
        "x-gf-sub": ura_number.value,
        "x-gf-audience": "audience",
        "x-gf-scope": "nvi:read",
        "x-gf-cert-type": "oin",
        "x-gf-organization-name": "Test Organization",
    }


def test_serialize_should_succeed(auth_headers: AuthHeaders, auth_headers_dict: dict[str, Any]) -> None:
    actual = auth_headers.model_dump()

    assert actual == auth_headers_dict


def test_serialize_with_alias_should_succeed(auth_headers: AuthHeaders, header_data: dict[str, Any]) -> None:
    expected = header_data.copy()
    expected["x-gf-scope"] = [AuthorizationScope.READ]
    actual = auth_headers.model_dump(by_alias=True)

    assert actual == expected


def test_deserialize_should_succeed(auth_headers_dict: dict[str, Any], auth_headers: AuthHeaders) -> None:
    actual = AuthHeaders(**auth_headers_dict)

    assert actual == auth_headers


def test_deserialize_with_alias_should_succeed(auth_headers: AuthHeaders, header_data: dict[str, Any]) -> None:
    data = header_data.copy()

    actual = AuthHeaders(**data)

    assert actual == auth_headers


def test_deserialize_should_panic_with_invalid_ura(
    auth_headers_dict: dict[str, Any],
) -> None:
    data = auth_headers_dict.copy()
    data["ura"] = "invalid"

    with pytest.raises(ValueError) as exec:
        AuthHeaders(**data)

    assert "Invalid URA Number in header" in str(exec.value)


def test_from_request_should_succeed(header_data: dict[str, Any], auth_headers: AuthHeaders) -> None:
    mock_request = Mock(spec=Request)
    headers = header_data.copy()
    mock_request.headers = headers

    actual = AuthHeaders.from_request(mock_request)

    assert actual == auth_headers


def test_from_request_should_panic_with_missing_prop(
    header_data: dict[str, Any],
) -> None:
    data = header_data.copy()
    data.pop("x-gf-sub")
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    with pytest.raises(ValueError) as exec:
        AuthHeaders.from_request(mock_request)

    assert "x-gf-sub is required for AuthHeaders" in str(exec.value)


@pytest.mark.parametrize(
    "header_name",
    [
        "x-gf-act-sub",
        "x-gf-act-cn",
        "x-gf-sub",
        "x-gf-audience",
        "x-gf-scope",
        "x-gf-cert-type",
        "x-gf-organization-name",
    ],
)
def test_from_request_should_panic_with_any_missing_required_header(
    header_data: dict[str, Any],
    header_name: str,
) -> None:
    data = header_data.copy()
    data.pop(header_name)
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    with pytest.raises(ValueError) as exec:
        AuthHeaders.from_request(mock_request)

    assert f"{header_name} is required for AuthHeaders" in str(exec.value)


def test_from_request_should_succeed_without_source_id(
    header_data: dict[str, Any],
) -> None:
    """source_id is the only optional header; it is the only field declaring a default."""
    data = header_data.copy()
    data.pop("x-gf-source-id")
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    actual = AuthHeaders.from_request(mock_request)

    assert actual.source_id is None
    assert actual.oin == "oin123"


@pytest.mark.parametrize("value", ["nvi:invalid-scope", "prs:oprf", "nvi:read_typo prs:read"])
def test_from_header_should_panic_without_a_known_scope(
    header_data: dict[str, Any],
    value: str,
) -> None:
    """A token that grants this service nothing is refused up front, rather than left to
    fail the requirement of each individual route."""
    data = header_data.copy()
    data["x-gf-scope"] = value
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    with pytest.raises(ValueError) as exec:
        AuthHeaders.from_request(mock_request)

    assert "x-gf-scope must hold at least one known scope" in str(exec.value)


@pytest.mark.parametrize("value", ["", " ", "\t", "  \t "])
def test_from_header_should_panic_with_empty_scope(
    header_data: dict[str, Any],
    value: str,
) -> None:
    """An empty header used to pass validation and yield an empty scope list."""
    data = header_data.copy()
    data["x-gf-scope"] = value
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    with pytest.raises(ValueError) as exec:
        AuthHeaders.from_request(mock_request)

    assert "x-gf-scope must hold at least one known scope" in str(exec.value)


def test_from_header_should_accept_multiple_scopes(
    header_data: dict[str, Any],
) -> None:
    data = header_data.copy()
    data["x-gf-scope"] = "nvi:read nvi:create"
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    actual = AuthHeaders.from_request(mock_request)

    assert actual.scope == [AuthorizationScope.READ, AuthorizationScope.CREATE]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("nvi:read prs:oprf", [AuthorizationScope.READ]),
        ("prs:oprf nvi:read", [AuthorizationScope.READ]),
        ("lmr:write nvi:read nvi:create", [AuthorizationScope.READ, AuthorizationScope.CREATE]),
    ],
)
def test_from_header_should_ignore_unknown_scopes_alongside_a_known_one(
    header_data: dict[str, Any],
    value: str,
    expected: list[AuthorizationScope],
) -> None:
    """An access token may carry scopes belonging to other services. Those must not fail
    the request, and must not grant anything here either."""
    data = header_data.copy()
    data["x-gf-scope"] = value
    mock_request = Mock(spec=Request)
    mock_request.headers = data

    actual = AuthHeaders.from_request(mock_request)

    assert actual.scope == expected


@pytest.mark.parametrize("sub", ["ura:{ura}", "{ura}"])
def test_deserialize_accepts_a_typed_or_bare_ura(header_data: dict[str, Any], ura_number: UraNumber, sub: str) -> None:
    actual = AuthHeaders.model_validate({**header_data, "x-gf-sub": sub.format(ura=ura_number.value)})

    assert actual.ura == ura_number.value


def test_deserialize_pads_a_typed_ura() -> None:
    assert AuthHeaders.validate_ura_number("ura:123") == "00000123"


@pytest.mark.parametrize("sub", ["oin:00000099000000001000", "kvk:12345678", "abc:12345678", "ura:abc", "ura:"])
def test_deserialize_rejects_other_types_and_invalid_uras(header_data: dict[str, Any], sub: str) -> None:
    with pytest.raises(ValueError, match="Invalid URA Number in header"):
        AuthHeaders.model_validate({**header_data, "x-gf-sub": sub})
