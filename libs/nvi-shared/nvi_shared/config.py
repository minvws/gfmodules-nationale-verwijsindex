import configparser
import os
from enum import Enum

from gfmodules.logging import ConfigLogging as GFConfigLogging
from gfmodules.logging.ini import split_comma_separated
from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator

DEFAULT_CONFIG_PATH = "app.conf"
CONFIG_PATH_VARIABLE = "FASTAPI_CONFIG_PATH"


class ConfigError(Exception):
    pass


class LogLevel(str, Enum):
    debug = "debug"
    info = "info"
    warning = "warning"
    error = "error"
    critical = "critical"


class ConfigLogging(GFConfigLogging):
    _split_console_streams = field_validator("console_streams", mode="before")(split_comma_separated())
    _split_syslog_streams = field_validator("syslog_streams", mode="before")(split_comma_separated())


class ConfigDatabase(BaseModel):
    dsn: SecretStr
    create_tables: bool = Field(default=False)
    retry_backoff: list[float] = Field(default=[0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 4.8, 6.4, 10.0])
    pool_size: int = Field(default=5, ge=0, lt=100)
    max_overflow: int = Field(default=10, ge=0, lt=100)
    pool_pre_ping: bool = Field(default=False)
    pool_recycle: int = Field(default=3600, ge=0)

    _split_retry_backoff = field_validator("retry_backoff", mode="before")(split_comma_separated(float))


class ConfigUvicorn(BaseModel):
    swagger_enabled: bool = Field(default=False)
    docs_url: str = Field(default="/docs")
    redoc_url: str = Field(default="/redoc")
    document_gf_headers: bool = Field(default=False)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8502, gt=0, lt=65535)
    reload: bool = Field(default=True)
    reload_delay: float = Field(default=1)
    reload_dirs: list[str] = Field(default=["."])
    use_ssl: bool = Field(default=False)
    ssl_base_dir: str | None = None
    ssl_cert_file: str | None = None
    ssl_key_file: str | None = None
    root_path: str = Field(default="")


class ConfigTracing(BaseModel):
    enabled: bool = Field(default=False)
    endpoint: str | None = None
    service_name: str | None = None
    tracer_name: str | None = None


class ConfigStats(BaseModel):
    enabled: bool = Field(default=False)
    host: str | None = None
    port: int | None = None
    module_name: str | None = None


def config_path() -> str:
    return os.environ.get(CONFIG_PATH_VARIABLE) or DEFAULT_CONFIG_PATH


def read_ini_file(path: str) -> dict[str, dict[str, str]]:
    ini_data = configparser.ConfigParser()
    ini_data.read(path)
    return {
        section: {key: value for key, value in ini_data[section].items() if value != ""}
        for section in ini_data.sections()
    }


def describe_validation_error(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
        for error in exc.errors(include_input=False, include_url=False, include_context=False)
    )


def load_config[ConfigT: BaseModel](model: type[ConfigT], path: str | None = None) -> ConfigT:
    try:
        return model.model_validate(read_ini_file(path or config_path()))
    except ValidationError as e:
        raise ConfigError(f"Configuration validation error: {describe_validation_error(e)}") from None
