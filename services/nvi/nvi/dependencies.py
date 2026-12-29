from typing import Any

import inject

from nvi.config import Config
from nvi.db.db import Database
from nvi.services.auth.header import AuthHeaderService
from nvi.services.crypto_service_api_client import CryptoServiceApiClient
from nvi.services.fhir.bundle import BundleService
from nvi.services.fhir.localization_list import LocalizationListService
from nvi.services.key_info import KeyInfoService
from nvi.services.pseudonym_referral_service import PseudonymReferralService
from nvi.utils.load_capability_statement import CapabilityStatement


def get_default_config() -> Config:
    return inject.instance(Config)


def get_database() -> Database:
    return inject.instance(Database)


def get_key_info_service() -> KeyInfoService:
    return inject.instance(KeyInfoService)


def get_crypto_service_api_client() -> CryptoServiceApiClient:
    return inject.instance(CryptoServiceApiClient)


def get_pseudonym_referral_service() -> PseudonymReferralService:
    return inject.instance(PseudonymReferralService)


def get_auth_header_service() -> AuthHeaderService:
    return inject.instance(AuthHeaderService)


def get_capability_statement() -> dict[str, Any]:
    return inject.instance(CapabilityStatement)


def get_bundle_service() -> BundleService:
    return inject.instance(BundleService)


def get_localization_list_service() -> LocalizationListService:
    return inject.instance(LocalizationListService)
