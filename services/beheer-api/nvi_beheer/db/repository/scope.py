from collections.abc import Sequence

from sqlalchemy import select

from nvi_beheer.db.decorator import repository
from nvi_beheer.db.models.scope import ScopeEntity
from nvi_beheer.db.repository.base import RepositoryBase
from nvi_beheer.models.scopes import AuthorizationScope


@repository(ScopeEntity)
class ScopeRepository(RepositoryBase):
    def find_many(self, scopes: list[AuthorizationScope] | None = None) -> Sequence[ScopeEntity]:
        stmt = select(ScopeEntity)
        if scopes:
            stmt = stmt.where(ScopeEntity.name.in_(scopes))

        return self.db_session.execute(stmt).scalars().all()
