import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gfmodules.logging.testing import assert_event_emitted, capture_records

from app.debug.crypto_service_api_client_mock import CryptoServiceApiClientMock
from app.logging.events import Log
from app.models.auth.data import AuthorizationScope
from app.models.fhir.resources.data import PSEUDONYM_SYSTEM
from app.models.pseudonym import EncryptedPseudonym
from app.models.ura import UraNumber
from app.services.key_info import KeyInfoService
from app.services.referral_service import ReferralService
from tests.conftest import TEST_PSEUDONYM_TOKEN, make_list_resource
from tests.routers.conftest import (
    TEST_SOURCE_ID,
    TEST_URA,
    make_auth_context,
    make_localize_auth_context,
    make_test_client,
)

FHIR_JSON = {"Content-Type": "application/fhir+json"}


def _body(**kwargs: Any) -> dict[str, Any]:
    return make_list_resource(**kwargs).model_dump(by_alias=True, exclude_none=True, mode="json")


def _seed_referrals(referral_service: ReferralService, key_info_service: KeyInfoService, amount: int) -> None:
    """Store referrals for different patients of the test client's URA and source."""
    key_id = key_info_service.get_many()[0].id
    for i in range(amount):
        referral_service.add_one(
            encrypted_pseudonym=EncryptedPseudonym(encrypted_data=f"pseudonym-{i}", iv="iv"),
            ura_number=UraNumber(TEST_URA),
            source=TEST_SOURCE_ID,
            key_id=key_id,
        )


def _links(bundle: dict[str, Any]) -> dict[str, str]:
    return {link["relation"]: link["url"] for link in bundle.get("link", [])}


@pytest.fixture()
def client(
    referral_service: ReferralService,
    crypto_client: CryptoServiceApiClientMock,
    key_info_service: KeyInfoService,
) -> TestClient:
    """Managing client authenticated as TEST_SOURCE_ID with create/read/delete scopes."""
    key_info_service.add_one("nvi-label", "AES_CBC")
    return make_test_client(referral_service, crypto_client, key_info_service, make_auth_context())


@pytest.fixture()
def localize_client(
    referral_service: ReferralService,
    crypto_client: CryptoServiceApiClientMock,
    key_info_service: KeyInfoService,
) -> TestClient:
    """Client with LOCALIZE scope only and no source_id in its claims."""
    key_info_service.add_one("nvi-label", "AES_CBC")
    return make_test_client(referral_service, crypto_client, key_info_service, make_localize_auth_context())


class TestCreate:
    def test_creates_list_resource(self, client: TestClient) -> None:
        response = client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        assert response.status_code == 201
        assert response.json()["resourceType"] == "List"

    def test_invalid_pseudonym_returns_422_without_the_token(self, client: TestClient) -> None:
        token = "not-a-valid-token!!!"

        response = client.post("/fhir/List", json=_body(pseudonym=token), headers=FHIR_JSON)

        assert response.status_code == 422
        body = response.json()
        assert body["resourceType"] == "OperationOutcome"
        assert body["issue"][0]["severity"] == "error"
        assert body["issue"][0]["code"] == "invalid"
        assert "List.subject.identifier.value" in body["issue"][0]["details"]["text"]
        assert token not in response.text

    def test_is_idempotent(self, client: TestClient) -> None:
        first = client.post("/fhir/List", json=_body(), headers=FHIR_JSON)
        second = client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        assert first.status_code == 201
        assert second.status_code == 200
        # The duplicate returns the stored record rather than creating a second one.
        assert second.json()["id"] == first.json()["id"]

    def test_rejects_source_that_differs_from_claims(self, client: TestClient) -> None:
        response = client.post("/fhir/List", json=_body(source_id="SOMEONE-ELSE"), headers=FHIR_JSON)

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "path",
        [
            ("extension", 0, "valueReference", "identifier", "system"),
            ("source", "identifier", "system"),
        ],
        ids=["ura-system", "device-system"],
    )
    def test_logs_a_list_with_a_wrong_naming_system_as_an_invalid_request(
        self, client: TestClient, path: tuple[str | int, ...]
    ) -> None:
        body = _body()
        node: Any = body
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = "urn:wrong"

        with capture_records() as records:
            response = client.post("/fhir/List", json=body, headers=FHIR_JSON)

        assert response.status_code == 400
        assert_event_emitted(
            records, Log.INVALID_REQUEST, represented_organization_identifier=TEST_URA, http_status=400
        )

    def test_requires_create_scope(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(scopes=[AuthorizationScope.READ]),
        )

        response = client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        assert response.status_code == 403

    def test_rejects_a_caller_without_a_source_id(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(source_id=None),
        )

        response = client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        assert response.status_code == 403


class TestGet:
    def test_returns_created_resource(self, client: TestClient) -> None:
        created = client.post("/fhir/List", json=_body(), headers=FHIR_JSON).json()

        response = client.get(f"/fhir/List/{created['id']}")

        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_requires_read_scope(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(scopes=[AuthorizationScope.CREATE]),
        )

        response = client.get("/fhir/List/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 403


class TestQuery:
    def test_subject_query_is_documented_as_a_string(self, client: TestClient) -> None:
        document = client.get("/openapi.json").json()
        parameters = document["paths"]["/fhir/List"]["get"]["parameters"]
        subject = next(parameter for parameter in parameters if parameter["name"] == "subject:identifier")
        schema = subject["schema"]

        assert any(option.get("type") == "string" for option in schema.get("anyOf", [schema]))

    def test_returns_bundle_for_own_source(self, client: TestClient) -> None:
        client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        response = client.get("/fhir/List", params={"source:identifier": TEST_SOURCE_ID})

        assert response.status_code == 200
        assert response.json()["resourceType"] == "Bundle"

    def test_rejects_source_that_differs_from_claims(self, client: TestClient) -> None:
        response = client.get("/fhir/List", params={"source:identifier": "SOMEONE-ELSE"})

        assert response.status_code == 403

    def test_accepts_and_ignores_the_deprecated_code_param(self, client: TestClient) -> None:
        client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        without_code = client.get("/fhir/List", params={"source:identifier": TEST_SOURCE_ID})
        with_code = client.get("/fhir/List", params={"source:identifier": TEST_SOURCE_ID, "code": "any-domain"})

        assert with_code.status_code == 200
        assert with_code.json()["total"] == without_code.json()["total"] == 1

    def test_rejects_unknown_params(self, client: TestClient) -> None:
        response = client.get("/fhir/List", params={"source:identifier": TEST_SOURCE_ID, "_sort": "date"})

        assert response.status_code == 422

    def test_localize_query_needs_no_source_match(self, localize_client: TestClient) -> None:
        response = localize_client.get("/fhir/List", params={"subject:identifier": TEST_PSEUDONYM_TOKEN})

        assert response.status_code == 200
        assert response.json()["resourceType"] == "Bundle"

    def test_invalid_pseudonym_returns_422_without_the_token(self, localize_client: TestClient) -> None:
        token = "not-a-valid-token!!!"

        response = localize_client.get("/fhir/List", params={"subject:identifier": token})

        assert response.status_code == 422
        body = response.json()
        assert body["resourceType"] == "OperationOutcome"
        assert body["issue"][0]["severity"] == "error"
        assert body["issue"][0]["code"] == "invalid"
        assert token not in response.text

    def test_keeps_the_subject_token_out_of_the_logs(self, localize_client: TestClient) -> None:
        with capture_records("app") as records:
            response = localize_client.get("/fhir/List", params={"subject:identifier": "leaky-token-value"})

        assert response.status_code == 422
        assert_event_emitted(records, Log.INVALID_REQUEST, http_status=422)
        assert not [entry for entry in records if "leaky-token-value" in json.dumps(entry.payload)]

    def test_logs_an_invalid_subject_token_reason_once(self, localize_client: TestClient) -> None:
        with capture_records() as records:
            localize_client.get("/fhir/List", params={"subject:identifier": f"{PSEUDONYM_SYSTEM}|not-a-token"})

        entry = assert_event_emitted(records, Log.INVALID_REQUEST, http_status=422)
        assert entry.message["error_reason"] == (
            "query.subject:identifier: Value error, Invalid pseudonym in subject:identifier"
        )

    def test_localize_query_requires_localize_scope(self, client: TestClient) -> None:
        response = client.get("/fhir/List", params={"subject:identifier": TEST_PSEUDONYM_TOKEN})

        assert response.status_code == 403

    def test_source_query_requires_only_read_scope(self, client: TestClient) -> None:
        response = client.get(
            "/fhir/List",
            params={"subject:identifier": TEST_PSEUDONYM_TOKEN, "source:identifier": TEST_SOURCE_ID},
        )

        assert response.status_code == 200


class TestQueryPagination:
    def test_returns_the_requested_page(
        self, client: TestClient, referral_service: ReferralService, key_info_service: KeyInfoService
    ) -> None:
        _seed_referrals(referral_service, key_info_service, 5)

        response = client.get("/fhir/List", params={"_count": 2, "_offset": 2})

        assert response.status_code == 200
        bundle = response.json()
        assert bundle["total"] == 5
        assert len(bundle["entry"]) == 2

    def test_links_navigate_through_all_pages(
        self, client: TestClient, referral_service: ReferralService, key_info_service: KeyInfoService
    ) -> None:
        _seed_referrals(referral_service, key_info_service, 5)

        ids: list[str] = []
        url: str | None = "/fhir/List?source:identifier=" + TEST_SOURCE_ID + "&_count=2"
        while url is not None:
            bundle = client.get(url).json()
            ids += [entry["resource"]["id"] for entry in bundle["entry"]]
            url = _links(bundle).get("next")

        assert len(ids) == 5
        assert len(set(ids)) == 5

    def test_links_keep_the_search_parameters(self, client: TestClient) -> None:
        response = client.get("/fhir/List", params={"source:identifier": TEST_SOURCE_ID, "_count": 2})

        self_link = _links(response.json())["self"]
        assert "source%3Aidentifier=SRC-001" in self_link
        assert "_count=2" in self_link

    @pytest.mark.parametrize("params", [{"_count": 0}, {"_count": -1}, {"_offset": -1}, {"_count": "many"}])
    def test_rejects_invalid_paging_parameters(self, client: TestClient, params: dict[str, Any]) -> None:
        response = client.get("/fhir/List", params=params)

        assert response.status_code == 422

    def test_delete_by_query_does_not_accept_paging_parameters(self, client: TestClient) -> None:
        response = client.delete("/fhir/List", params={"source:identifier": TEST_SOURCE_ID, "_count": 2})

        assert response.status_code == 422


class TestDelete:
    def test_deletes_by_id(self, client: TestClient) -> None:
        created = client.post("/fhir/List", json=_body(), headers=FHIR_JSON).json()

        response = client.delete(f"/fhir/List/{created['id']}")

        assert response.status_code == 200

    def test_delete_by_id_requires_a_source_id(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(source_id=None),
        )

        response = client.delete("/fhir/List/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 403

    def test_delete_by_id_hides_another_sources_resource_behind_404(
        self,
        client: TestClient,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        created = client.post("/fhir/List", json=_body(), headers=FHIR_JSON).json()
        sibling = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(source_id="SRC-002"),
        )

        response = sibling.delete(f"/fhir/List/{created['id']}")

        assert response.status_code == 404
        assert client.get(f"/fhir/List/{created['id']}").status_code == 200

    def test_delete_by_id_answers_another_uras_resource_like_an_unknown_id(
        self,
        client: TestClient,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        created = client.post("/fhir/List", json=_body(), headers=FHIR_JSON).json()
        other_ura = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(ura="99999999"),
        )

        foreign = other_ura.delete(f"/fhir/List/{created['id']}")
        unknown = other_ura.delete("/fhir/List/00000000-0000-0000-0000-000000000000")

        assert foreign.status_code == unknown.status_code == 404
        assert foreign.json() == unknown.json()
        assert client.get(f"/fhir/List/{created['id']}").status_code == 200

    def test_delete_by_query_requires_a_source_id(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(source_id=None),
        )

        response = client.delete("/fhir/List", params={"subject:identifier": TEST_PSEUDONYM_TOKEN})

        assert response.status_code == 403

    def test_delete_by_query_rejects_source_that_differs_from_claims(self, client: TestClient) -> None:
        response = client.delete("/fhir/List", params={"source:identifier": "SOMEONE-ELSE"})

        assert response.status_code == 403

    def test_delete_by_query_accepts_own_source(self, client: TestClient) -> None:
        client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        response = client.delete("/fhir/List", params={"source:identifier": TEST_SOURCE_ID})

        assert response.status_code == 200

    def test_delete_by_query_ignores_the_deprecated_code_param(self, client: TestClient) -> None:
        client.post("/fhir/List", json=_body(), headers=FHIR_JSON)

        response = client.delete("/fhir/List", params={"source:identifier": TEST_SOURCE_ID, "code": "any-domain"})

        assert response.status_code == 200

    def test_invalid_pseudonym_returns_422_without_the_token(self, client: TestClient) -> None:
        token = "not-a-valid-token!!!"

        response = client.delete("/fhir/List", params={"subject:identifier": token})

        assert response.status_code == 422
        body = response.json()
        assert body["resourceType"] == "OperationOutcome"
        assert body["issue"][0]["severity"] == "error"
        assert body["issue"][0]["code"] == "invalid"
        assert token not in response.text

    def test_delete_by_query_reports_not_found_when_nothing_matched(self, client: TestClient) -> None:
        # Nothing was registered, so the bulk delete matches no rows.
        response = client.delete("/fhir/List", params={"source:identifier": TEST_SOURCE_ID})

        assert response.status_code == 404
        assert response.json()["issue"][0]["code"] == "not-found"


@pytest.mark.usefixtures("rejecting_exchange")
def test_logs_a_failed_search_as_a_failed_query(client: TestClient) -> None:
    params = {"subject:identifier": TEST_PSEUDONYM_TOKEN, "source:identifier": TEST_SOURCE_ID}
    with capture_records() as records:
        response = client.get("/fhir/List", params=params)

    assert response.status_code == 400
    assert_event_emitted(
        records, Log.REFERRAL_QUERY_FAILED, represented_organization_identifier=TEST_URA, http_status=400
    )
    assert records.for_event(Log.LOCALIZATION_FAILED) == []


@pytest.mark.usefixtures("rejecting_exchange")
def test_logs_a_failed_bulk_delete(client: TestClient) -> None:
    with capture_records() as records:
        response = client.delete("/fhir/List", params={"subject:identifier": TEST_PSEUDONYM_TOKEN})

    assert response.status_code == 400
    assert_event_emitted(
        records, Log.REFERRALS_DELETE_FAILED, represented_organization_identifier=TEST_URA, http_status=400
    )
