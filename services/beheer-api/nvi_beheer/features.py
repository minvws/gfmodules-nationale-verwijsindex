from nvi_beheer.config import Config, get_config
from nvi_shared.features import Feature, FeatureInfo, select_enabled

FEATURES: list[Feature[Config]] = [
    Feature(
        info=FeatureInfo(
            id="organizations",
            title="Organizations",
            description="Register and manage organizations, identified by their URA number",
        ),
        enabled=lambda _: True,
    ),
    Feature(
        info=FeatureInfo(
            id="clients",
            title="Clients",
            description="Register and manage the clients of an organization",
        ),
        enabled=lambda _: True,
    ),
    Feature(
        info=FeatureInfo(
            id="certificates",
            title="Certificates",
            description="Manage the certificates of organizations and clients",
        ),
        enabled=lambda _: True,
    ),
    Feature(
        info=FeatureInfo(
            id="sources",
            title="Sources",
            description="Manage the sources of organizations and clients",
        ),
        enabled=lambda _: True,
    ),
]


def enabled_features() -> list[FeatureInfo]:
    return select_enabled(FEATURES, get_config())
