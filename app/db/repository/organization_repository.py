from uuid import UUID

from sqlalchemy import ColumnElement, ScalarSelect, and_, select

from app.db.decorator import repository
from app.db.models.organization import OrganizationEntity, ura_external_id
from app.db.repository.respository_base import RepositoryBase


def _active_with(ura_number: str) -> ColumnElement[bool]:
    """
    The active organization with the URA number. Only one active organization can carry a URA number.
    """
    return and_(OrganizationEntity.external_id == ura_external_id(ura_number), OrganizationEntity.deleted_at.is_(None))


def active_organization_id(ura_number: str) -> ScalarSelect[UUID]:
    return select(OrganizationEntity.id).where(_active_with(ura_number)).scalar_subquery()


@repository(OrganizationEntity)
class OrganizationRepository(RepositoryBase):
    def find_active(self, ura_number: str) -> OrganizationEntity | None:
        """Find the active organization using only SELECT privileges on admin tables."""
        stmt = select(OrganizationEntity).where(_active_with(ura_number))
        return self.db_session.execute(stmt).scalars().first()
