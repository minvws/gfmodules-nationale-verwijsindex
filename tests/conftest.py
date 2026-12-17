from collections.abc import Callable, Generator
from typing import Any
from uuid import uuid4

import gfmodules.logging as gflog
import pytest
from gfmodules.logging import ConfigLogging
from gfmodules.logging.testing import reset_for_tests
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import DataPointT, InMemoryMetricReader, NumberDataPoint
from pydantic import SecretStr

from app.config import ConfigDatabase
from app.db.db import Database
from app.db.models.key_info import KeyInfoEntity
from app.db.models.organization import OrganizationEntity, ura_external_id
from app.db.models.referral import ReferralEntity
from app.db.repository.key_info_repository import KeyInfoRepository
from app.db.repository.referral_repository import ReferralRepository
from app.debug.crypto_service_api_client_mock import CryptoServiceApiClientMock
from app.logging.events import Log
from app.metrics import UsageMetrics
from app.models.fhir.elements import (
    CodeableConcept,
    Coding,
    Identifier,
    Reference,
)
from app.models.fhir.resources.data import (
    DEVICE_SYSTEM,
    EMPTY_REASON_SYSTEM,
    PSEUDONYM_SYSTEM,
    URA_SYSTEM,
    URA_SYSTEM_EXTENSION,
)
from app.models.fhir.resources.localization_list.resource import (
    LocalizationList,
    ReferenceExtension,
)
from app.models.ura import UraNumber
from app.services.auth.header import AuthHeaderService
from app.services.http import HttpService
from app.services.key_info import KeyInfoService
from app.services.pseudonym_referral_service import PseudonymReferralService
from app.services.pseudonym_resolver import PseudonymResolver
from app.services.referral_service import ReferralService
from tests.test_config import get_test_config

# A url-safe base64 token decoding to {"evaluated_output": "JWE", "blind_factor": "BF"},
# which is the shape `decode_url_safe_token` expects of List.subject.
TEST_PSEUDONYM_TOKEN = "eyJldmFsdWF0ZWRfb3V0cHV0IjogIkpXRSIsICJibGluZF9mYWN0b3IiOiAiQkYifQ"

# URA numbers the tests register referrals for. Registering requires an active organization with the URA number.
REGISTERED_URAS = ("00000001", "00000002", "00000003", "00000123", "00000456", "99999999")

type OrganizationFor = Callable[[str], OrganizationEntity]


def register_organizations(database: Database) -> None:
    with database.get_db_session() as session:
        for ura in REGISTERED_URAS:
            session.add(OrganizationEntity(id=uuid4(), external_id=ura_external_id(ura)))
        session.commit()


type MetricPoints = Callable[[str], list[DataPointT]]
type CounterValue = Callable[[str, dict[str, str]], int]


def make_list_resource(
    ura: str = "00000001",
    source_id: str = "SRC-001",
    pseudonym: str | None = TEST_PSEUDONYM_TOKEN,
) -> LocalizationList:
    return LocalizationList(
        extension=[
            ReferenceExtension(
                value_reference=Reference(identifier=Identifier(system=URA_SYSTEM, value=ura)),
                url=URA_SYSTEM_EXTENSION,
            )
        ],
        status="current",
        mode="working",
        subject=(
            Reference(identifier=Identifier(system=PSEUDONYM_SYSTEM, value=pseudonym))
            if pseudonym is not None
            else None
        ),
        source=Reference(identifier=Identifier(system=DEVICE_SYSTEM, value=source_id), type="Device"),
        empty_reason=CodeableConcept(coding=[Coding(system=EMPTY_REASON_SYSTEM, code="withheld")]),
    )


@pytest.fixture(autouse=True)
def logging_catalogue() -> Generator[None, Any, None]:
    """``strict_fields`` turns a field no stream carries into a test failure."""
    gflog.configure(
        config=ConfigLogging(console_streams=["debug"], access_logs=True),
        loglevel="DEBUG",
        catalogue=Log,
        strict_fields=True,
    )
    try:
        yield
    finally:
        reset_for_tests()


@pytest.fixture(autouse=True)
def database() -> Generator[Database, Any, None]:
    config_database = ConfigDatabase(dsn=SecretStr("sqlite:///:memory:"), retry_backoff=[])
    db = Database(config_database=config_database)
    db.generate_tables()
    register_organizations(db)
    try:
        yield db
    finally:
        db.engine.dispose()


@pytest.fixture
def referral_repository(database: Database) -> ReferralRepository:
    return ReferralRepository(db_session=database.get_db_session())


@pytest.fixture
def key_info_repository(database: Database) -> KeyInfoRepository:
    return KeyInfoRepository(db_session=database.get_db_session())


@pytest.fixture
def http_service() -> HttpService:
    config = get_test_config()
    return HttpService(
        endpoint=config.crypto_service_api.endpoint,
        timeout=config.crypto_service_api.timeout,
        mtls_cert=config.crypto_service_api.mtls_cert,
        mtls_key=config.crypto_service_api.mtls_key,
        verify_ca=config.crypto_service_api.verify_ca,
    )


@pytest.fixture(scope="session")
def ura_number() -> UraNumber:
    return UraNumber("00000123")


@pytest.fixture
def mock_key_info() -> KeyInfoEntity:
    return KeyInfoEntity(label="label-1", mechanism="AES_CBC", active=True)


@pytest.fixture(params=["prefixed", "bare"], ids=["org-prefixed", "org-bare"])
def organization_for(request: pytest.FixtureRequest) -> OrganizationFor:
    """
    An unsaved active organization per URA number, the same one for every call within a test. It is stored together
    with the first referral that is linked to it. Every test runs once with an external_id of ura:<URA> and once
    with the bare URA number, as an nvi-beheer-api that stores bare identifiers writes it.
    """
    organizations: dict[str, OrganizationEntity] = {}

    def get(ura_number: str) -> OrganizationEntity:
        if ura_number not in organizations:
            external_id = ura_external_id(ura_number) if request.param == "prefixed" else ura_number
            organizations[ura_number] = OrganizationEntity(id=uuid4(), external_id=external_id)
        return organizations[ura_number]

    return get


@pytest.fixture
def mock_referral_entity(organization_for: OrganizationFor) -> ReferralEntity:
    return ReferralEntity(
        organization=organization_for("0000123"),
        pseudonym="some-pseudonym",
        source="Some-Device",
    )


@pytest.fixture
def metric_reader() -> InMemoryMetricReader:
    return InMemoryMetricReader()


@pytest.fixture
def meter_provider(metric_reader: InMemoryMetricReader) -> MeterProvider:
    return MeterProvider(metric_readers=[metric_reader])


@pytest.fixture
def metric_points(metric_reader: InMemoryMetricReader) -> MetricPoints:
    """Look up the data points ``metric_reader`` has collected so far for a metric name."""

    def points(name: str) -> list[DataPointT]:
        data = metric_reader.get_metrics_data()
        if data is None:
            return []
        return [
            point
            for resource_metrics in data.resource_metrics
            for scope_metrics in resource_metrics.scope_metrics
            for metric in scope_metrics.metrics
            if metric.name == name
            for point in metric.data.data_points
        ]

    return points


@pytest.fixture
def counter_value(metric_points: MetricPoints) -> CounterValue:
    """Sum a counter's data points whose attributes exactly match the given attributes."""
    return lambda name, attributes: sum(
        int(point.value)
        for point in metric_points(name)
        if isinstance(point, NumberDataPoint) and dict(point.attributes or {}) == attributes
    )


@pytest.fixture
def usage_metrics(meter_provider: MeterProvider) -> UsageMetrics:
    return UsageMetrics(meter_provider)


@pytest.fixture
def referral_service(database: Database, usage_metrics: UsageMetrics) -> ReferralService:
    return ReferralService(database=database, usage_metrics=usage_metrics)


@pytest.fixture
def key_info_service(database: Database) -> KeyInfoService:
    return KeyInfoService(database)


@pytest.fixture
def pseudonym_referral_service(
    referral_service: ReferralService, key_info_service: KeyInfoService
) -> PseudonymReferralService:
    resolver = PseudonymResolver(crypto_client=CryptoServiceApiClientMock(), key_info_service=key_info_service)
    return PseudonymReferralService(referral_service=referral_service, pseudonym_resolver=resolver)


@pytest.fixture
def auth_header_service() -> AuthHeaderService:
    config = get_test_config()
    return AuthHeaderService(expected_audiences=config.authorization_headers.expected_audiences)
