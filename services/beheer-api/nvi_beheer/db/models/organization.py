from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Index, String, text
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from nvi_beheer.db.models.base import CommonColumns
from nvi_beheer.db.models.organization_scope import organizations_scopes_association
from nvi_beheer.db.types.external_id_type import UraExternalIdType
from nvi_beheer.models.external_id import UraExternalId

if TYPE_CHECKING:
    from nvi_beheer.db.models.certificate import CertificateEntity
    from nvi_beheer.db.models.client import ClientEntity
    from nvi_beheer.db.models.scope import ScopeEntity
    from nvi_beheer.db.models.source import SourceEntity


class OrganizationEntity(CommonColumns):
    __tablename__ = "organizations"
    __table_args__ = (
        Index(
            "uq_organizations_external_id_active",
            "external_id",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"schema": "admin"},
    )
    external_id: Mapped[UraExternalId] = mapped_column("external_id", UraExternalIdType)
    name: Mapped[str] = mapped_column("name", String)

    clients: Mapped[list[ClientEntity]] = relationship(back_populates="organization", lazy="raise")
    certificates: Mapped[list[CertificateEntity]] = relationship(back_populates="organization", lazy="raise")
    scopes: Mapped[list[ScopeEntity]] = relationship(secondary=organizations_scopes_association)
    sources: Mapped[list[SourceEntity]] = relationship(back_populates="organization", lazy="raise")
