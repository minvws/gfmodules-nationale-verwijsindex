from pydantic import SecretStr

from nvi_beheer.config import Config, ConfigApp, ConfigUvicorn
from nvi_shared.config import ConfigDatabase, ConfigLogging, ConfigStats, ConfigTracing, LogLevel, read_ini_file


def get_test_config() -> Config:
    return Config(
        app=ConfigApp(
            loglevel=LogLevel.error,
        ),
        logging=ConfigLogging(
            syslog_path=None,
            application_id="nvi-beheer-api",
            include_traces=True,
            console_streams=["debug"],
        ),
        database=ConfigDatabase(
            dsn=SecretStr("sqlite:///:memory:"),
            create_tables=True,
        ),
        telemetry=ConfigTracing(
            enabled=False,
            endpoint=None,
            service_name=None,
            tracer_name=None,
        ),
        stats=ConfigStats(enabled=False, host=None, port=None, module_name=None),
        uvicorn=ConfigUvicorn(
            docs_url="/docs",
            redoc_url="/redoc",
            swagger_enabled=True,
            ssl_base_dir="/ssl",
            ssl_cert_file="/file.cert",
            ssl_key_file="/file.key",
        ),
    )


def test_the_example_config_reads_the_logging_streams() -> None:
    logging = ConfigLogging.model_validate(read_ini_file("app.conf.example")["logging"])

    assert logging.syslog_streams == ["app", "siem", "public_inspect"]
    assert logging.console_streams == ["debug"]
