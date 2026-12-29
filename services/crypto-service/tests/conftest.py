from collections.abc import Generator, Iterator
from typing import Any

import gfmodules.logging as gflog
import pytest
from gfmodules.logging import ConfigLogging
from gfmodules.logging.testing import reset_for_tests

from nvi_crypto import config as config_module
from nvi_crypto.config import (
    Config,
)
from nvi_crypto.logging.events import Log
from tests.test_config import get_test_config

config_module._CONFIG = get_test_config()


@pytest.fixture(autouse=True)
def logging_catalogue() -> Generator[None, Any, None]:
    gflog.configure(
        config=ConfigLogging(console_streams=["debug"], access_logs=True),
        loglevel="DEBUG",
        catalogue=Log,
        logger_root="nvi_crypto",
        strict_fields=True,
    )
    try:
        yield
    finally:
        reset_for_tests()


@pytest.fixture(autouse=True)
def use_config() -> Iterator[Config]:
    previous = config_module._CONFIG
    config_module._CONFIG = get_test_config()
    try:
        yield config_module._CONFIG
    finally:
        config_module._CONFIG = previous
