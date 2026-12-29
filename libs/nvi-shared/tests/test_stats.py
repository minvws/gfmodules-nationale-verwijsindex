from fastapi import FastAPI
from fastapi.testclient import TestClient
from pytest_mock import MockerFixture

from nvi_shared.stats import StatsdMiddleware


def test_middleware_counts_and_times_requests(mocker: MockerFixture) -> None:
    stats = mocker.patch("nvi_shared.stats.get_stats").return_value
    app = FastAPI()
    app.add_middleware(StatsdMiddleware, module_name="service")

    TestClient(app).get("/health")

    stats.inc.assert_called_once_with("service.http.request.get./health")
    assert stats.timing.call_args.args[0] == "service.http.response_time"
