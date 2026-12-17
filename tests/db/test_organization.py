from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.db import Database
from app.db.models.organization import OrganizationEntity, ura_external_id
from app.db.repository.organization_repository import OrganizationRepository, active_organization_id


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


def test_ura_number_should_accept_a_bare_external_id() -> None:
    assert OrganizationEntity(external_id="10000123").ura_number == "10000123"


def test_find_active_should_match_a_prefixed_and_a_bare_external_id(database: Database) -> None:
    prefixed_id, bare_id = uuid4(), uuid4()
    with database.get_db_session() as session:
        session.add(OrganizationEntity(id=prefixed_id, external_id="ura:10000123"))
        session.add(OrganizationEntity(id=bare_id, external_id="10000456"))
        session.commit()

        repository = session.get_repository(OrganizationRepository)
        prefixed = repository.find_active("10000123")
        bare = repository.find_active("10000456")
        unknown = repository.find_active("10000789")

    assert prefixed is not None and prefixed.id == prefixed_id
    assert bare is not None and bare.id == bare_id
    assert unknown is None


def test_find_active_should_prefer_the_prefixed_row_when_both_forms_are_active(database: Database) -> None:
    prefixed_id = uuid4()
    with database.get_db_session() as session:
        session.add(OrganizationEntity(id=uuid4(), external_id="10000123"))
        session.add(OrganizationEntity(id=prefixed_id, external_id="ura:10000123"))
        session.commit()

        found = session.get_repository(OrganizationRepository).find_active("10000123")
        # the subquery used to filter referrals must yield a single id, not fail on two rows
        subquery_id = session.session.execute(select(active_organization_id("10000123"))).scalar_one()

    assert found is not None and found.id == prefixed_id
    assert subquery_id == prefixed_id


def test_find_active_should_skip_deleted_rows_in_either_form(database: Database) -> None:
    active_id = uuid4()
    with database.get_db_session() as session:
        session.add(OrganizationEntity(id=uuid4(), external_id="ura:10000123", deleted_at=datetime.now(UTC)))
        session.add(OrganizationEntity(id=active_id, external_id="10000123"))
        session.add(OrganizationEntity(id=uuid4(), external_id="10000456", deleted_at=datetime.now(UTC)))
        session.commit()

        repository = session.get_repository(OrganizationRepository)
        found = repository.find_active("10000123")
        deleted = repository.find_active("10000456")

    assert found is not None and found.id == active_id
    assert deleted is None
