from pathlib import Path

import pytest
from pydantic import BaseModel

from nvi_shared.config import ConfigDatabase, ConfigError, load_config


class ExampleConfig(BaseModel):
    database: ConfigDatabase


def test_load_config_reads_sections_and_ignores_empty_values(tmp_path: Path) -> None:
    path = tmp_path / "app.conf"
    path.write_text("[database]\ndsn=sqlite:///:memory:\nretry_backoff=0.1, 0.2\npool_size=\n")

    config = load_config(ExampleConfig, str(path))

    assert config.database.retry_backoff == [0.1, 0.2]
    assert config.database.pool_size == 5


def test_load_config_does_not_leak_rejected_values(tmp_path: Path) -> None:
    path = tmp_path / "app.conf"
    path.write_text("[database]\ndsn=postgresql://user:secret@host/db\npool_size=many\n")

    with pytest.raises(ConfigError, match="database.pool_size") as error:
        load_config(ExampleConfig, str(path))

    assert "secret" not in str(error.value)
    assert "many" not in str(error.value)
