from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from nvi_beheer.db.models.base import CommonColumns
from nvi_beheer.db.models.client_certificate import clients_certificates_association
from nvi_beheer.db.models.client_scope import clients_scopes_association
from nvi_beheer.db.models.client_source import clients_sources_association

if TYPE_CHECKING:
    from nvi_beheer.db.models.certificate import CertificateEntity
    from nvi_beheer.db.models.organization import OrganizationEntity
    from nvi_beheer.db.models.scope import ScopeEntity
    from nvi_beheer.db.models.source import SourceEntity


class ClientEntity(CommonColumns):
    __tablename__ = "clients"
    __table_args__ = ({"schema": "admin"},)

    name: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(String)
    organization_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("admin.organizations.id"))

    organization: Mapped[OrganizationEntity] = relationship(back_populates="clients", lazy="raise")
    scopes: Mapped[list[ScopeEntity]] = relationship(
        secondary=clients_scopes_association,
        primaryjoin="and_(ClientEntity.id == admin.clients_scopes.c.client_id, ClientEntity.organization_id == admin.clients_scopes.c.organization_id)",
        secondaryjoin="ScopeEntity.id == admin.clients_scopes.c.scope_id",
    )
    certificates: Mapped[list[CertificateEntity]] = relationship(
        back_populates="clients", secondary=clients_certificates_association, lazy="raise"
    )
    sources: Mapped[list[SourceEntity]] = relationship(
        back_populates="clients", secondary=clients_sources_association, lazy="raise"
    )
