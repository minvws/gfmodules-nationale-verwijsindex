from collections.abc import Generator

import pytest
from gfmodules.logging import LoggingStreams
from gfmodules.logging.testing import capture_stream
from pydantic import SecretStr
from pytest_mock import MockerFixture
from sqlalchemy.exc import DatabaseError, OperationalError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from nvi_shared.config import ConfigDatabase
from nvi_shared.db import Database


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)


@pytest.fixture
def database() -> Generator[Database]:
    database = Database(ConfigDatabase(dsn=SecretStr("sqlite:///:memory:"), retry_backoff=[0]), Base.metadata)
    database.generate_tables()
    yield database
    database.engine.dispose()


def test_failed_commit_is_not_retried_and_reaches_app_and_siem(database: Database, mocker: MockerFixture) -> None:
    with (
        capture_stream(LoggingStreams.APP, "service.db") as app,
        capture_stream(LoggingStreams.SIEM, "service.db") as siem,
        database.get_db_session() as session,
    ):
        session.add(Item(id=1))
        commit = mocker.patch.object(
            session.session, "commit", side_effect=OperationalError("COMMIT", None, Exception("gone"))
        )
        with pytest.raises(DatabaseError, match="nothing was committed"):
            session.commit()

    commit.assert_called_once()
    assert [message["error_type"] for message in app] == ["OperationalError"]
    assert [message["error_type"] for message in siem] == ["OperationalError"]


def test_read_is_retried(database: Database, mocker: MockerFixture) -> None:
    with database.get_db_session() as session:
        rollback = mocker.patch.object(
            session.session, "rollback", side_effect=[OperationalError("SELECT", None, Exception("gone")), None]
        )
        session.rollback()

    assert rollback.call_count == 2
