import logging

import inject

from app.config import (
    Config,
    ConfigCryptoServiceApi,
    get_config,
)
from app.db.db import Database
from app.debug.crypto_service_api_client_mock import CryptoServiceApiClientMock
from app.metrics import UsageMetrics
from app.services.auth.header import AuthHeaderService
from app.services.crypto_service_api_client import CryptoServiceApiClient
from app.services.fhir.bundle import BundleService
from app.services.fhir.localization_list import LocalizationListService
from app.services.key_info import KeyInfoService, KeyInfoServiceMock
from app.services.pseudonym_referral_service import PseudonymReferralService
from app.services.pseudonym_resolver import PseudonymResolver
from app.services.referral_service import ReferralService
from app.telemetry import create_meter_provider
from app.utils.load_capability_statement import (
    CapabilityStatement,
    load_capability_statement,
)

logger = logging.getLogger(__name__)


def container_config(binder: inject.Binder) -> None:
    config = get_config()

    binder.bind(Config, config)
    meter_provider = create_meter_provider(config.telemetry)

    capability_statement = load_capability_statement()
    binder.bind(CapabilityStatement, capability_statement)

    db = Database(config_database=config.database)
    binder.bind(Database, db)

    usage_metrics = UsageMetrics(meter_provider)
    referral_service = ReferralService(database=db, usage_metrics=usage_metrics)
    binder.bind(ReferralService, referral_service)

    key_info_service = create_key_info_service(config.crypto_service_api, db)
    binder.bind(KeyInfoService, key_info_service)

    auth_header_service = AuthHeaderService(expected_audiences=config.authorization_headers.expected_audiences)
    binder.bind(AuthHeaderService, auth_header_service)

    crypto_client = create_crypto_service_api_client(config.crypto_service_api)
    binder.bind(CryptoServiceApiClient, crypto_client)

    pseudonym_resolver = PseudonymResolver(
        crypto_client=crypto_client,
        key_info_service=key_info_service,
    )
    pseudonym_referral_service = PseudonymReferralService(
        referral_service=referral_service,
        pseudonym_resolver=pseudonym_resolver,
    )
    binder.bind(PseudonymReferralService, pseudonym_referral_service)

    localization_list_service = LocalizationListService(
        referral_service=referral_service,
        pseudonym_referral_service=pseudonym_referral_service,
        default_page_size=config.pagination.default_page_size,
        max_page_size=config.pagination.max_page_size,
    )
    binder.bind(LocalizationListService, localization_list_service)

    bundle_service = BundleService(localization_list_service, max_entries=config.fhir.max_bundle_entries)
    binder.bind(BundleService, bundle_service)

    binder.bind(ConfigCryptoServiceApi, config.crypto_service_api)


def create_key_info_service(config: ConfigCryptoServiceApi, db: Database) -> KeyInfoService:
    if config.enabled:
        return KeyInfoService(db)
    return KeyInfoServiceMock(db)


def create_crypto_service_api_client(
    config: ConfigCryptoServiceApi,
) -> CryptoServiceApiClient:
    if config.enabled:
        return CryptoServiceApiClient(config)
    return CryptoServiceApiClientMock()


def configure() -> None:
    inject.configure(container_config, once=True)
