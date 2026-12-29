import socket
from typing import Any, Self
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

from nvi_shared.config import ConfigDatabase, ConfigLogging, LogLevel, load_config
from nvi_shared.config import ConfigUvicorn as SharedConfigUvicorn


class ConfigApp(BaseModel):
    loglevel: LogLevel = Field(default=LogLevel.info)


class ConfigCryptoServiceApi(BaseModel):
    enabled: bool = Field(default=True)
    endpoint: str
    timeout: int = Field(default=30, gt=0)
    mtls_cert: str | None = None
    mtls_key: str | None = None
    verify_ca: str | bool = Field(default=True)


def process_instance_id() -> str:
    return f"{socket.gethostname()}-{uuid4().hex[:8]}"


class ConfigTelemetry(BaseModel):
    metrics_enabled: bool = Field(default=False)
    endpoint: str | None = None
    service_name: str | None = None
    instance_id: str = Field(default_factory=process_instance_id)
    metrics_export_interval_ms: int = Field(default=15000, gt=0)


class ConfigAuthorizationHeaders(BaseModel):
    expected_audiences: list[str]

    @field_validator("expected_audiences", mode="before")
    @classmethod
    def validate_aud(cls, data: Any) -> list[str]:
        if isinstance(data, str):
            return data.split()

        if isinstance(data, list):
            return data

        raise ValueError("Invalid input on `expected_audience`, please check config")


class ConfigPagination(BaseModel):
    default_page_size: int = Field(default=50, ge=1)
    max_page_size: int = Field(default=100, ge=1)

    @model_validator(mode="after")
    def validate_page_sizes(self) -> Self:
        if self.default_page_size > self.max_page_size:
            raise ValueError("`default_page_size` cannot be larger than `max_page_size`")
        return self


class ConfigUvicorn(SharedConfigUvicorn):
    reload_dirs: list[str] = Field(default=["nvi"])


class Config(BaseModel):
    app: ConfigApp
    logging: ConfigLogging
    database: ConfigDatabase
    crypto_service_api: ConfigCryptoServiceApi
    telemetry: ConfigTelemetry
    uvicorn: ConfigUvicorn
    authorization_headers: ConfigAuthorizationHeaders
    pagination: ConfigPagination = Field(default_factory=ConfigPagination)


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
