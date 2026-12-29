from __future__ import annotations

import random
import re
from collections.abc import Callable
from time import sleep
from types import TracebackType
from typing import TYPE_CHECKING, Any, NoReturn, Self

import gfmodules.logging as gflog
from sqlalchemy import Delete, Engine, Insert, Result
from sqlalchemy.exc import DatabaseError, DataError, OperationalError, PendingRollbackError
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.sql.selectable import TypedReturnsRows

from nvi_shared.db.events import DatabaseEvents
from nvi_shared.loggers import service_logger

if TYPE_CHECKING:
    from nvi_shared.db.repository import RepositoryBase

_VARCHAR_LIMIT = re.compile(r"character varying\((\d+)\)")


def _longest_value(params: Any) -> int | None:
    if isinstance(params, dict):
        params = params.values()
    elif not isinstance(params, (list, tuple)):
        params = (params,)
    return max((len(value) for value in params if isinstance(value, (str, bytes))), default=None)


def _present(fields: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in fields.items() if value is not None}


def _schema_error_fields(exc: DataError) -> dict[str, Any]:
    diag = getattr(exc.orig, "diag", None)
    limit = _VARCHAR_LIMIT.search(str(exc.orig))
    return _present(
        {
            "exception_type": type(exc.orig).__name__,
            "table": getattr(diag, "table_name", None),
            "column": getattr(diag, "column_name", None),
            "value_length": _longest_value(exc.params),
            "column_limit": int(limit.group(1)) if limit else None,
        }
    )


def _operation_error_fields(exc: DatabaseError) -> dict[str, Any]:
    diag = getattr(exc.orig, "diag", None)
    return _present(
        {
            "exception_type": type(exc.orig).__name__,
            "table": getattr(diag, "table_name", None),
            "constraint": getattr(diag, "constraint_name", None),
        }
    )


class DbSession:
    def __init__(self, engine: Engine, retry_backoff: list[float], commit: bool = False) -> None:
        self._engine = engine
        self._retry_backoff = retry_backoff
        self._commit = commit
        self._logger = service_logger("db")

    def __enter__(self) -> Self:
        self.session = Session(self._engine, expire_on_commit=False)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        try:
            if exc_type is None and self._commit:
                self.commit()
        finally:
            self.session.close()

    def get_repository[RepositoryT: RepositoryBase](self, repository_class: type[RepositoryT]) -> RepositoryT:
        return repository_class(self)

    def add(self, entry: DeclarativeBase) -> None:
        self._run_once(self.session.add, entry)

    def delete(self, entry: DeclarativeBase) -> None:
        self._run_once(self.session.delete, entry)

    def commit(self) -> None:
        self._run_once(self.session.commit)

    def flush(self) -> None:
        self._run_once(self.session.flush)

    def rollback(self) -> None:
        self._retry(self.session.rollback)

    def delete_stmt(self, stmt: Delete) -> Result[*tuple[Any, ...]]:
        return self._retry(self.session.execute, stmt)

    def execute[*Row](self, stmt: TypedReturnsRows[*Row] | Insert) -> Result[*Row]:
        return self._retry(self.session.execute, stmt)

    def begin(self) -> Any:
        return self._retry(self.session.begin)

    def _run_once[**P, T](self, operation: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return operation(*args, **kwargs)
        except OperationalError as e:
            gflog.emit(
                self._logger,
                DatabaseEvents.SYS_DB_CONNECTION_FAILED,
                "Database connection failed, discarding the pending work",
                fields={"error_type": type(e).__name__},
            )
            self._discard(e)
        except PendingRollbackError as e:
            self._logger.exception("Transaction failed, discarding its pending work")
            self._discard(e)
        except DatabaseError as e:
            self._log_database_error(e)
            self.session.rollback()
            raise
        except Exception:
            self._logger.exception("Unexpected error during transaction, discarding its pending work")
            self.session.rollback()
            raise

    def _discard(self, cause: Exception) -> NoReturn:
        self.session.rollback()
        raise DatabaseError("Transaction failed, nothing was committed", None, cause) from cause

    def _log_database_error(self, exc: DatabaseError) -> None:
        if isinstance(exc, DataError):
            gflog.emit(
                self._logger,
                DatabaseEvents.SYS_DB_SCHEMA_ERROR,
                "Database rejected the data for its schema",
                fields=_schema_error_fields(exc),
            )
        else:
            gflog.emit(
                self._logger,
                DatabaseEvents.SYS_DB_OPERATION_FAILED,
                "Database rejected the operation",
                fields=_operation_error_fields(exc),
            )

    def _retry[**P, T](self, operation: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
        backoff = self._retry_backoff
        attempt = 0

        while True:
            try:
                return operation(*args, **kwargs)
            except PendingRollbackError as e:
                self._logger.warning("Retrying operation due to PendingRollbackError: %s", e)
                self.session.rollback()
            except OperationalError as e:
                attempt += 1
                gflog.emit(
                    self._logger,
                    DatabaseEvents.SYS_DB_CONNECTION_FAILED,
                    "Database connection failed",
                    fields={
                        "error_type": type(e).__name__,
                        "retry_attempt": attempt,
                        "backoff_seconds": backoff[0] if backoff else 0,
                    },
                )
            except DatabaseError as e:
                self._log_database_error(e)
                raise
            except Exception as e:
                self._logger.warning("Generic Exception during operation: %s", e)
                raise

            if not backoff:
                self._logger.error("Operation failed after all retries")
                raise DatabaseError("Operation failed after all retries", None, BaseException())

            sleep(backoff[0] + random.uniform(0, 0.1))
            backoff = backoff[1:]
