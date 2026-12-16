from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.db import Database
from app.db.models.organization import OrganizationEntity, ura_external_id
from app.db.repository.organization_repository import OrganizationRepository


def test_organizations_live_in_admin_schema(database: Database) -> None:
    with Session(database.engine) as session:
        session.add(OrganizationEntity(id=uuid4(), external_id="10000123", deleted_at=datetime.now(UTC)))
        session.commit()

        actual = session.scalars(select(OrganizationEntity).where(OrganizationEntity.external_id == "10000123")).one()
        in_admin_schema = session.scalar(
            text("SELECT count(*) FROM admin.organizations WHERE external_id = '10000123'")
        )

    assert actual.deleted_at is not None
    assert in_admin_schema == 1


def test_ura_external_id_should_prefix_the_ura_number() -> None:
    assert ura_external_id("10000123") == "ura:10000123"


def test_ura_number_should_strip_the_prefix() -> None:
    assert OrganizationEntity(external_id="ura:10000123").ura_number == "10000123"


def test_find_active_should_match_on_the_prefixed_external_id(database: Database) -> None:
    prefixed_id, bare_id = uuid4(), uuid4()
    with database.get_db_session() as session:
        session.add(OrganizationEntity(id=prefixed_id, external_id="ura:10000123"))
        session.add(OrganizationEntity(id=bare_id, external_id="10000456"))
        session.commit()

        repository = session.get_repository(OrganizationRepository)
        found = repository.find_active("10000123")
        not_migrated = repository.find_active("10000456")

    assert found is not None
    assert found.id == prefixed_id
    assert not_migrated is None
