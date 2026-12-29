from sqlalchemy import Engine, MetaData, StaticPool, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from nvi_shared.config import ConfigDatabase
from nvi_shared.db.session import DbSession
from nvi_shared.loggers import service_logger


def failure_reason(error: Exception) -> str:
    cause = error.orig if isinstance(error, DBAPIError) and error.orig else error
    return str(cause).partition("\n")[0] or type(cause).__name__


def _create_sqlite_engine(dsn: str) -> Engine:
    engine = create_engine(dsn, connect_args={"check_same_thread": False, "uri": True}, poolclass=StaticPool)
    with engine.connect() as connection:
        connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.execute(text("ATTACH DATABASE ':memory:' AS admin"))
    return engine


def _create_engine(config: ConfigDatabase) -> Engine:
    dsn = config.dsn.get_secret_value()
    if "sqlite://" in dsn:
        return _create_sqlite_engine(dsn)
    return create_engine(
        dsn,
        pool_pre_ping=config.pool_pre_ping,
        pool_recycle=config.pool_recycle,
        pool_size=config.pool_size,
        max_overflow=config.max_overflow,
    )


class Database:
    def __init__(self, config_database: ConfigDatabase, metadata: MetaData):
        self._retry_backoff = config_database.retry_backoff
        self._metadata = metadata
        try:
            self.engine = _create_engine(config_database)
        except Exception:
            service_logger("db").exception("Error while connecting to database")
            raise

    def generate_tables(self) -> None:
        service_logger("db").info("Generating tables...")
        self._metadata.create_all(self.engine)

    def health_error(self) -> str | None:
        try:
            with Session(self.engine) as session:
                session.execute(text("SELECT 1"))
        except Exception as e:
            logger = service_logger("db")
            logger.exception("Database health check failed")
            return f"Database check failed: {failure_reason(e)}"
        return None

    def get_db_session(self, commit: bool = False) -> DbSession:
        return DbSession(self.engine, self._retry_backoff, commit)
