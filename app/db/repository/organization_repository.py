from uuid import UUID

from sqlalchemy import ColumnElement, ScalarSelect, Select, and_, case, select

from app.db.decorator import repository
from app.db.models.organization import OrganizationEntity, ura_external_id
from app.db.repository.respository_base import RepositoryBase


def _active_with(ura_number: str) -> ColumnElement[bool]:
    """
    The active organization with the URA number. Its external_id is ura:<URA>, or the bare URA number when it was
    written by an nvi-beheer-api that stores bare identifiers (before migration, or with external_id_storage=bare).
    """
    return and_(
        OrganizationEntity.external_id.in_([ura_external_id(ura_number), ura_number]),
        OrganizationEntity.deleted_at.is_(None),
    )


def _select_active(ura_number: str) -> Select[OrganizationEntity]:
    # Only one active organization should carry a URA number, but a bare and a prefixed row for the same URA can
    # both exist for a while: prefer the prefixed one, and never return more than one.
    prefixed_first = case((OrganizationEntity.external_id == ura_external_id(ura_number), 0), else_=1)
    return select(OrganizationEntity).where(_active_with(ura_number)).order_by(prefixed_first).limit(1)


def active_organization_id(ura_number: str) -> ScalarSelect[UUID]:
    return _select_active(ura_number).with_only_columns(OrganizationEntity.id).scalar_subquery()


@repository(OrganizationEntity)
class OrganizationRepository(RepositoryBase):
    def find_active(self, ura_number: str) -> OrganizationEntity | None:
        """Find the active organization using only SELECT privileges on admin tables."""
        return self.db_session.execute(_select_active(ura_number)).scalars().first()
