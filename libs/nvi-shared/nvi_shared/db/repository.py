from collections.abc import Callable

from sqlalchemy.orm import DeclarativeBase

from nvi_shared.db.session import DbSession


class RepositoryBase:
    def __init__(self, db_session: DbSession):
        self.db_session = db_session


repository_registry: dict[type[DeclarativeBase], type[RepositoryBase]] = {}


def repository[T: type[RepositoryBase]](model_class: type[DeclarativeBase]) -> Callable[[T], T]:
    def register(repository_class: T) -> T:
        repository_registry[model_class] = repository_class
        return repository_class

    return register
