import pytest
from pytest_mock import MockerFixture
from requests import HTTPError, Response

from nvi_shared.http import HttpService


def service(strict: bool) -> HttpService:
    return HttpService("https://example.test", 5, None, None, True, raise_for_status=strict, allow_redirects=strict)


@pytest.fixture(autouse=True)
def bad_request(mocker: MockerFixture) -> None:
    response = Response()
    response.status_code = 400
    mocker.patch("nvi_shared.http.request", return_value=response)


def test_error_status_raises_when_requested() -> None:
    with pytest.raises(HTTPError):
        service(strict=True).do_request("GET")


def test_error_status_is_returned_otherwise() -> None:
    assert service(strict=False).do_request("GET").status_code == 400
