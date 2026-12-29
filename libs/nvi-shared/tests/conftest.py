from collections.abc import Generator

import gfmodules.logging as gflog
import pytest
from gfmodules.logging import ConfigLogging, DefaultEventCatalogue
from gfmodules.logging.testing import reset_for_tests

from nvi_shared.db.events import DatabaseEvents


class Log(DatabaseEvents, DefaultEventCatalogue):
    SYS_APP_STARTED = DefaultEventCatalogue.SYS_APP_STARTED.with_id("1")
    SYS_APP_STOPPED = DefaultEventCatalogue.SYS_APP_STOPPED.with_id("2")
    SYS_APP_CRASHED = DefaultEventCatalogue.SYS_APP_CRASHED.with_id("3")
    SYS_UNHANDLED_EXCEPTION = DefaultEventCatalogue.SYS_UNHANDLED_EXCEPTION.with_id("4")
    SYS_MISSING_CORRELATION_ID = DefaultEventCatalogue.SYS_MISSING_CORRELATION_ID.with_id("5")


@pytest.fixture(autouse=True)
def logging_catalogue() -> Generator[None]:
    gflog.configure(
        config=ConfigLogging(console_streams=["app", "siem"]),
        loglevel="DEBUG",
        catalogue=Log,
        strict_fields=True,
        logger_root="service",
    )
    yield
    reset_for_tests()
