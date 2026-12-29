from typing import Any, Literal

from gfmodules.logging import correlation_headers
from requests import HTTPError, Response, request
from requests.exceptions import ConnectionError, Timeout

from nvi_shared.loggers import service_logger


class HttpService:
    def __init__(
        self,
        endpoint: str,
        timeout: int,
        mtls_cert: str | None,
        mtls_key: str | None,
        verify_ca: str | bool,
        *,
        raise_for_status: bool,
        allow_redirects: bool,
    ):
        self._endpoint = endpoint
        self._timeout = timeout
        self._cert = (mtls_cert, mtls_key) if mtls_cert and mtls_key else mtls_cert
        self._verify_ca = verify_ca
        self._raise_for_status = raise_for_status
        self._allow_redirects = allow_redirects

    def do_request(
        self,
        method: Literal["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"],
        sub_route: str = "",
        data: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        form_data: dict[str, Any] | None = None,
    ) -> Response:
        if data is not None and form_data is not None:
            raise ValueError("Cannot provide both 'data' and 'form_data' in the same request.")

        logger = service_logger("http")
        try:
            response = request(
                method=method,
                url=f"{self._endpoint}/{sub_route}" if sub_route else self._endpoint,
                params=params,
                headers={**(headers or {}), **correlation_headers()},
                timeout=self._timeout,
                cert=self._cert,
                verify=self._verify_ca,
                allow_redirects=self._allow_redirects,
                json=data,
                data=form_data,
            )
            if self._raise_for_status:
                response.raise_for_status()
            return response
        except (ConnectionError, Timeout):
            logger.exception("Request failed")
            raise
        except HTTPError as e:
            if 400 <= e.response.status_code < 500:
                logger.warning("Received client error HTTP status: %s (%s)", e.response.status_code, e)
            else:
                logger.exception("HTTP error occurred")
            raise
