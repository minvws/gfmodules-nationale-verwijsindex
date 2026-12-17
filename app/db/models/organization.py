from datetime import datetime
from uuid import UUID

from sqlalchemy import TIMESTAMP, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.models.base import Base

URA_PREFIX = "ura:"


def ura_external_id(ura_number: str) -> str:
    """
    The external_id the nvi-beheer-api stores for an organization with the URA number.
    """
    return f"{URA_PREFIX}{ura_number}"


class OrganizationEntity(Base):
    """
    Organizations managed by the nvi-beheer-api. NVI only reads this table.
    """

    __tablename__ = "organizations"
    __table_args__ = ({"schema": "admin"},)

    id: Mapped[UUID] = mapped_column("id", Uuid, primary_key=True)
    external_id: Mapped[str] = mapped_column("external_id", String)
    deleted_at: Mapped[datetime | None] = mapped_column("deleted_at", TIMESTAMP)

    @property
    def ura_number(self) -> str:
        """
        The URA number: the external_id is ura:<URA>, or the bare URA number when the nvi-beheer-api stored it bare.
        """
        return self.external_id.removeprefix(URA_PREFIX)
