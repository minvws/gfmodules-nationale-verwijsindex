from collections.abc import Sequence

from sqlalchemy import select

from nvi_beheer.db.models.scope import ScopeEntity
from nvi_beheer.models.scopes import AuthorizationScope
from nvi_shared.db import RepositoryBase, repository


@repository(ScopeEntity)
class ScopeRepository(RepositoryBase):
    def find_many(self, scopes: list[AuthorizationScope] | None = None) -> Sequence[ScopeEntity]:
        stmt = select(ScopeEntity)
        if scopes:
            stmt = stmt.where(ScopeEntity.name.in_(scopes))

        return self.db_session.execute(stmt).scalars().all()
