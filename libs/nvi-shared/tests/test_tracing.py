from fastapi import FastAPI
from pytest_mock import MockerFixture

from nvi_shared.config import ConfigTracing
from nvi_shared.tracing import setup_tracing


def test_setup_tracing_instruments_the_application(mocker: MockerFixture) -> None:
    mocker.patch("nvi_shared.tracing.OTLPSpanExporter")
    mocker.patch("nvi_shared.tracing.BatchSpanProcessor")
    mocker.patch("nvi_shared.tracing.trace.set_tracer_provider")
    mocker.patch("nvi_shared.tracing.RequestsInstrumentor")
    instrument = mocker.patch("nvi_shared.tracing.FastAPIInstrumentor.instrument_app")
    app = FastAPI()

    setup_tracing(app, ConfigTracing(endpoint="http://localhost:4317"))

    instrument.assert_called_once_with(app)
