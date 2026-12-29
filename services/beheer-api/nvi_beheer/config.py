from pydantic import BaseModel, Field

from nvi_beheer.db.types.external_id_type import StorageFormat
from nvi_shared.config import ConfigDatabase, ConfigLogging, ConfigStats, ConfigTracing, LogLevel, load_config
from nvi_shared.config import ConfigUvicorn as SharedConfigUvicorn


class ConfigApp(BaseModel):
    loglevel: LogLevel = Field(default=LogLevel.info)
    # How organization and certificate identifiers are written to the shared admin schema: bare (12345678) for
    # as long as components that only read bare identifiers may run (NVI before v0.2.10, nvi-beheer-api before
    # v0.2.3), typed (ura:12345678) after that. Both forms are always read.
    external_id_storage: StorageFormat = Field(default=StorageFormat.BARE)


class ConfigUvicorn(SharedConfigUvicorn):
    reload_dirs: list[str] = Field(default=["nvi_beheer"])


class Config(BaseModel):
    app: ConfigApp
    logging: ConfigLogging = Field(default_factory=ConfigLogging)
    database: ConfigDatabase
    telemetry: ConfigTracing
    stats: ConfigStats
    uvicorn: ConfigUvicorn


_CONFIG: Config | None = None


def reset_config() -> None:
    global _CONFIG
    _CONFIG = None


def set_config(config: Config) -> None:
    global _CONFIG
    _CONFIG = config


def get_config() -> Config:
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = load_config(Config)
    return _CONFIG
