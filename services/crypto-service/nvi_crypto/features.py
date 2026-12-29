from nvi_crypto.config import Config, get_config
from nvi_shared.features import Feature, FeatureInfo, select_enabled

FEATURES: list[Feature[Config]] = [
    Feature(
        info=FeatureInfo(
            id="pseudonym_processing",
            title="Pseudonym processing",
            description=("Decrypt a JWE from the NVI, unblind the pseudonym and encrypt it with an IV"),
        ),
        enabled=lambda _: True,
    ),
    Feature(
        info=FeatureInfo(
            id="hsm",
            title="HSM",
            description="Cryptographic operations run in the HSM instead of a mock",
        ),
        enabled=lambda config: not config.hsm_api.mock,
    ),
    Feature(
        info=FeatureInfo(
            id="public_key_test_endpoint",
            title="Public key test endpoint",
            description="Helper endpoint that returns the NVI public key as PEM",
        ),
        enabled=lambda _: True,
    ),
]


def enabled_features() -> list[FeatureInfo]:
    return select_enabled(FEATURES, get_config())
