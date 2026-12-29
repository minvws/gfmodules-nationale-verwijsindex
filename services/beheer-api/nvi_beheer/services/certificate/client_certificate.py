import logging
from uuid import UUID

import gfmodules.logging as gflog

from nvi_beheer import utils
from nvi_beheer.db.db import Database
from nvi_beheer.db.models.certificate import CertificateEntity
from nvi_beheer.db.models.organization import OrganizationEntity
from nvi_beheer.db.repository.client import ClientRepository
from nvi_beheer.db.repository.contexts.client_context import ClientCertificateQueryContext, ClientQueryContext
from nvi_beheer.db.repository.contexts.organization_context import (
    OrganizationCertificateQueryContext,
    OrganizationClientQueryContext,
    OrganizationQueryContext,
)
from nvi_beheer.db.repository.organization import OrganizationRepository
from nvi_beheer.exceptions import ConflictError, ForbiddenOperationError, RecordNotFoundError
from nvi_beheer.logging.audit import certificate_fields
from nvi_beheer.logging.events import Log
from nvi_beheer.models.certificates import (
    Certificate,
    CertificateCreate,
    CertificateUpdate,
    ClientCertificateQueryParams,
)

logger = logging.getLogger(__name__)


class ClientCertificateService:
    def __init__(self, database: Database) -> None:
        self.db = database

    def get_one(self, organization_id: UUID, client_id: UUID, id: UUID) -> Certificate:
        with self.db.get_db_session() as session:
            org_repo = session.get_repository(OrganizationRepository)
            if not org_repo.exists(organization_id):
                raise RecordNotFoundError(organization_id)

            client_repo = session.get_repository(ClientRepository)
            ctx = ClientQueryContext(
                id=client_id, organization_id=organization_id, certificate_ctx=ClientCertificateQueryContext(id=id)
            )

            client = client_repo.find(ctx)
            if client is None:
                raise RecordNotFoundError(client_id)

            if not client.certificates:
                raise RecordNotFoundError(id)

            cert = client.certificates[0]

            return Certificate.from_entity(cert)

    def get_many(
        self, organization_id: UUID, client_id: UUID, params: ClientCertificateQueryParams
    ) -> list[Certificate]:
        with self.db.get_db_session() as session:
            org_repo = session.get_repository(OrganizationRepository)
            if not org_repo.exists(organization_id):
                raise RecordNotFoundError(organization_id)

            cert_ctx = ClientCertificateQueryContext(
                domain=params.domain, organization_identifier=params.organization_identifier
            )
            ctx = ClientQueryContext(id=client_id, organization_id=organization_id, certificate_ctx=cert_ctx)

            client_repo = session.get_repository(ClientRepository)
            client = client_repo.find(ctx)
            if client is None:
                raise RecordNotFoundError(client_id)

            return [Certificate.from_entity(c) for c in client.certificates]

    def assign_one(self, organization_id: UUID, client_id: UUID, id: UUID) -> Certificate:
        with self.db.get_db_session(commit=True) as session:
            repo = session.get_repository(OrganizationRepository)
            cert_ctx = OrganizationCertificateQueryContext(id=id)
            ctx = OrganizationQueryContext(
                id=organization_id,
                client_ctx=OrganizationClientQueryContext(id=client_id, certificate_ctx=cert_ctx),
                certificate_ctx=cert_ctx,
            )
            org = repo.find(ctx=ctx)

            if org is None:
                raise RecordNotFoundError(organization_id)

            if not org.clients:
                raise RecordNotFoundError(client_id)

            if not org.certificates:
                raise RecordNotFoundError(id)

            target_cert = org.certificates[0]
            client = org.clients[0]

            if client.certificates:
                raise ConflictError(f"Certificate {id} already assigned to client {client_id}")

            client.certificates.append(target_cert)
            session.flush()
            assigned = Certificate.from_entity(target_cert)

        gflog.emit(
            logger,
            Log.CLIENT_CERTIFICATE_ASSIGNED,
            "Certificate assigned to client",
            fields={**certificate_fields(assigned), "client_id": str(client_id)},
        )
        return assigned

    def unassign_one(self, organization_id: UUID, client_id: UUID, id: UUID) -> Certificate:
        with self.db.get_db_session(commit=True) as session:
            org_repo = session.get_repository(OrganizationRepository)

            cert_ctx = OrganizationCertificateQueryContext(id=id)
            ctx = OrganizationQueryContext(
                id=organization_id,
                certificate_ctx=cert_ctx,
                client_ctx=OrganizationClientQueryContext(id=client_id, certificate_ctx=cert_ctx),
            )
            org = org_repo.find(ctx=ctx)
            if org is None:
                raise RecordNotFoundError(organization_id)

            if not org.clients:
                raise RecordNotFoundError(client_id)

            if not org.certificates:
                raise RecordNotFoundError(id)

            client = org.clients[0]
            if not client.certificates:
                raise RecordNotFoundError(f"Client {client_id} has not certificate {id} assigned")

            target = client.certificates.pop(0)
            session.flush()
            unassigned = Certificate.from_entity(target)

        gflog.emit(
            logger,
            Log.CLIENT_CERTIFICATE_UNASSIGNED,
            "Certificate unassigned from client",
            fields={**certificate_fields(unassigned), "client_id": str(client_id)},
        )
        return unassigned

    @staticmethod
    def get_client_certs_from_org(
        org: OrganizationEntity, certs: list[CertificateCreate] | list[CertificateUpdate]
    ) -> list[CertificateEntity]:
        org_cert_keys = [c.unique_key for c in org.certificates] if org.certificates else []
        client_cert_keys = [c.make_unique_key(org.id) for c in certs]
        if not utils.is_subset(org_cert_keys, client_cert_keys):
            raise ForbiddenOperationError("Client certs are not allowed to be assigned")

        return [c for c in org.certificates if c.unique_key in client_cert_keys] if org.certificates else []
