import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gfmodules.logging import LogEvent
from gfmodules.logging.testing import assert_event_emitted, capture_records

from app.debug.crypto_service_api_client_mock import CryptoServiceApiClientMock
from app.logging.events import Log
from app.models.auth.data import AuthorizationScope
from app.models.pseudonym import EncryptedPseudonym
from app.models.ura import UraNumber
from app.services.key_info import KeyInfoService
from app.services.referral_service import ReferralService
from tests.conftest import TEST_PSEUDONYM_TOKEN, make_list_resource
from tests.routers.conftest import TEST_SOURCE_ID, TEST_URA, make_auth_context, make_test_client

FHIR_JSON = {"Content-Type": "application/fhir+json"}


@pytest.fixture()
def client(
    referral_service: ReferralService,
    crypto_client: CryptoServiceApiClientMock,
    key_info_service: KeyInfoService,
) -> TestClient:
    key_info_service.add_one("nvi-label", "AES_CBC")
    return make_test_client(referral_service, crypto_client, key_info_service, make_auth_context())


@pytest.fixture
def read_client(
    referral_service: ReferralService,
    crypto_client: CryptoServiceApiClientMock,
    key_info_service: KeyInfoService,
) -> TestClient:
    key_info_service.add_one("nvi-label", "AES_CBC")
    return make_test_client(
        referral_service,
        crypto_client,
        key_info_service,
        make_auth_context(scopes=[AuthorizationScope.READ], source_id=None),
    )


def _bundle(*entries: dict[str, Any], bundle_type: str = "batch") -> dict[str, Any]:
    return {"resourceType": "Bundle", "type": bundle_type, "entry": list(entries)}


def _post_entry(ura: str = TEST_URA) -> dict[str, Any]:
    return {
        "request": {"method": "POST", "url": "List"},
        "resource": make_list_resource(ura=ura).model_dump(by_alias=True, exclude_none=True, mode="json"),
    }


class TestRegisterBundle:
    def test_processes_a_post_entry(self, client: TestClient) -> None:
        response = client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == "201"
        assert entry["resource"]["id"] is not None

    def test_ignores_the_deprecated_code_param_in_a_get_entry(self, client: TestClient) -> None:
        client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": "List?source:identifier=SRC-001&code=any-domain"}}),
            headers=FHIR_JSON,
        )

        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == "200"
        assert entry["resource"]["total"] == 1

    def test_answers_an_unsupported_method_with_405(self, client: TestClient) -> None:
        response = client.post("/fhir", json=_bundle({"request": {"method": "PUT", "url": "List"}}), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == "405"

    def test_answers_a_batch_with_a_batch_response(self, client: TestClient) -> None:
        response = client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        assert response.status_code == 200
        assert response.json()["type"] == "batch-response"

    def test_still_accepts_a_transaction_bundle(self, client: TestClient) -> None:
        response = client.post("/fhir", json=_bundle(_post_entry(), bundle_type="transaction"), headers=FHIR_JSON)

        assert response.status_code == 200
        assert response.json()["type"] == "searchset"
        assert response.json()["entry"][0]["response"]["status"] == "201"

    def test_rejects_an_empty_bundle(self, client: TestClient) -> None:
        response = client.post("/fhir", json=_bundle(), headers=FHIR_JSON)

        assert response.status_code == 400

    def test_reports_per_entry_outcomes_independently(self, client: TestClient) -> None:
        # One valid entry alongside one for another URA: the bundle still succeeds and
        # the failing entry carries its own status.
        response = client.post(
            "/fhir",
            json=_bundle(_post_entry(), _post_entry(ura="99999999")),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        statuses = [e["response"]["status"] for e in response.json()["entry"]]
        assert statuses == ["201", "403"]

    def test_get_validation_and_authorization_are_per_entry(self, read_client: TestClient) -> None:
        body = _bundle(
            {"request": {"method": "GET", "url": "/List?_count=abc"}},
            {"request": {"method": "GET", "url": "/List"}},
            {"request": {"method": "GET", "url": f"/List?subject:identifier={TEST_PSEUDONYM_TOKEN}&_count=1"}},
        )

        response = read_client.post("/fhir", json=body, headers=FHIR_JSON)

        assert response.status_code == 200
        entries = response.json()["entry"]
        assert [entry["response"]["status"] for entry in entries] == ["422", "200", "403"]
        invalid = entries[0]["response"]["outcome"]["issue"][0]
        assert invalid["code"] == "invalid"
        assert "_count" in invalid["details"]["text"]
        assert entries[1]["resource"]["type"] == "searchset"
        denied = entries[2]["response"]["outcome"]["issue"][0]
        assert denied["code"] == "forbidden"
        assert "nvi:localize" in denied["details"]["text"]

    def test_invalid_get_matches_standalone_without_search_scope(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
    ) -> None:
        client = make_test_client(
            referral_service, crypto_client, key_info_service, make_auth_context(scopes=[AuthorizationScope.CREATE])
        )
        body = _bundle(
            {"request": {"method": "GET", "url": "/List?_count=abc"}},
            {"request": {"method": "GET", "url": "/List"}},
        )

        standalone = client.get("/fhir/List?_count=abc")
        response = client.post("/fhir", json=body, headers=FHIR_JSON)

        assert standalone.status_code == 422
        assert response.status_code == 200
        invalid, denied = response.json()["entry"]
        assert invalid["response"]["status"] == str(standalone.status_code)
        assert denied["response"]["status"] == "403"
        assert "nvi:read" in denied["response"]["outcome"]["issue"][0]["details"]["text"]

    def test_pages_a_get_query_entry(self, client: TestClient) -> None:
        client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": "List?source:identifier=SRC-001&_count=1"}}),
            headers=FHIR_JSON,
        )

        result = response.json()["entry"][0]["resource"]
        assert result["total"] == 1
        assert result["link"] == [{"relation": "self", "url": "List?source%3Aidentifier=SRC-001&_count=1&_offset=0"}]

    def test_rejects_paging_parameters_on_a_delete_query_entry(self, client: TestClient) -> None:
        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "DELETE", "url": "List?source:identifier=SRC-001&_count=1"}}),
            headers=FHIR_JSON,
        )

        assert response.json()["entry"][0]["response"]["status"] == "422"

    def test_processes_a_get_query_entry(self, client: TestClient) -> None:
        client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": "List?source:identifier=SRC-001"}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == "200"
        assert entry["resource"]["resourceType"] == "Bundle"

    @pytest.mark.parametrize(
        ("url", "self_url"),
        [
            ("List", "List?_count=50&_offset=0"),
            ("/List", "/List?_count=50&_offset=0"),
            ("List?", "List?_count=50&_offset=0"),
            ("/List?", "/List?_count=50&_offset=0"),
        ],
    )
    def test_processes_a_get_query_entry_without_parameters(
        self,
        read_client: TestClient,
        referral_service: ReferralService,
        key_info_service: KeyInfoService,
        url: str,
        self_url: str,
    ) -> None:
        key_id = key_info_service.get_many()[0].id
        own_referrals = [
            referral_service.add_one(
                encrypted_pseudonym=EncryptedPseudonym(encrypted_data="own-pseudonym", iv="iv"),
                ura_number=UraNumber(TEST_URA),
                source=source,
                key_id=key_id,
            )[0]
            for source in (TEST_SOURCE_ID, "SRC-002")
        ]
        referral_service.add_one(
            encrypted_pseudonym=EncryptedPseudonym(encrypted_data="other-pseudonym", iv="iv"),
            ura_number=UraNumber("00000002"),
            source=TEST_SOURCE_ID,
            key_id=key_id,
        )

        response = read_client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == "200"
        result = entry["resource"]
        assert result["resourceType"] == "Bundle"
        assert result["type"] == "searchset"
        assert result["total"] == 2
        assert len(result["entry"]) == 2
        assert {item["resource"]["id"] for item in result["entry"]} == {str(r.id) for r in own_referrals}
        assert result["link"] == [{"relation": "self", "url": self_url}]

    @pytest.mark.parametrize("url", ["List", "/List", "List?", "/List?"])
    def test_returns_empty_searchset_for_get_without_parameters(self, read_client: TestClient, url: str) -> None:
        response = read_client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == "200"
        assert entry["resource"]["total"] == 0
        assert entry["resource"]["entry"] == []

    @pytest.mark.parametrize(
        "url",
        [
            "List?unsupported=",
            "List?_count=",
            "List?_offset=",
            "List?unsupported",
            "List?_count",
            "List?_offset",
            "List?source:identifier=",
            "List?subject:identifier=",
        ],
    )
    @pytest.mark.parametrize(
        ("scopes", "status"),
        [
            ([AuthorizationScope.READ], "200"),
            ([AuthorizationScope.LOCALIZE], "403"),
            ([AuthorizationScope.READ, AuthorizationScope.LOCALIZE], "200"),
        ],
    )
    def test_ignores_empty_get_parameters(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
        url: str,
        scopes: list[AuthorizationScope],
        status: str,
    ) -> None:
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(scopes=scopes, source_id=None),
        )

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "GET", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == status
        if status == "200":
            assert entry["resource"]["type"] == "searchset"
            assert entry["resource"]["total"] == 0
            assert entry["resource"]["entry"] == []
        else:
            assert "resource" not in entry

    @pytest.mark.parametrize(
        "url",
        [
            "List?source:identifier=SRC-001",
            "List?source:identifier=SRC-001&subject:identifier=",
        ],
    )
    def test_delete_query_stays_within_the_callers_ura_and_source(
        self,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
        url: str,
    ) -> None:
        key_info_service.add_one("nvi-label", "AES_CBC")
        client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(scopes=[AuthorizationScope.DELETE]),
        )
        key_id = key_info_service.get_many()[0].id
        protected_ids = set()
        for pseudonym, ura, source in (
            ("own-1", TEST_URA, TEST_SOURCE_ID),
            ("own-2", TEST_URA, TEST_SOURCE_ID),
            ("other-source", TEST_URA, "SRC-002"),
            ("other-ura", "00000002", TEST_SOURCE_ID),
        ):
            referral, _ = referral_service.add_one(
                encrypted_pseudonym=EncryptedPseudonym(encrypted_data=pseudonym, iv="iv"),
                ura_number=UraNumber(ura),
                source=source,
                key_id=key_id,
            )
            if ura != TEST_URA or source != TEST_SOURCE_ID:
                protected_ids.add(str(referral.id))

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "DELETE", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        assert response.json()["entry"][0]["response"]["status"] == "200"
        assert {str(referral.id) for referral in referral_service.get_many()} == protected_ids

    @pytest.mark.parametrize(
        "url",
        [
            "List",
            "/List",
            "List?",
            "/List?",
            "List?source:identifier=",
            "List?subject:identifier=",
            "List?source:identifier",
            "List?_count=",
            "List?_offset=",
            "List?unsupported=",
        ],
    )
    def test_delete_without_parameters_is_rejected_without_changing_records(
        self, client: TestClient, referral_service: ReferralService, url: str
    ) -> None:
        created = client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)
        assert created.json()["entry"][0]["response"]["status"] == "201"
        resource_id = created.json()["entry"][0]["resource"]["id"]

        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "DELETE", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        assert response.json()["entry"][0]["response"]["status"] == "422"
        assert {str(referral.id) for referral in referral_service.get_many()} == {resource_id}

    @pytest.mark.parametrize(
        ("scopes", "source_id"),
        [
            ([AuthorizationScope.READ], TEST_SOURCE_ID),
            ([AuthorizationScope.DELETE], None),
        ],
    )
    def test_queryless_delete_requires_delete_scope_and_authenticated_source(
        self,
        client: TestClient,
        referral_service: ReferralService,
        crypto_client: CryptoServiceApiClientMock,
        key_info_service: KeyInfoService,
        scopes: list[AuthorizationScope],
        source_id: str | None,
    ) -> None:
        created = client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)
        assert created.json()["entry"][0]["response"]["status"] == "201"
        resource_id = created.json()["entry"][0]["resource"]["id"]
        restricted_client = make_test_client(
            referral_service,
            crypto_client,
            key_info_service,
            make_auth_context(scopes=scopes, source_id=source_id),
        )

        response = restricted_client.post(
            "/fhir",
            json=_bundle({"request": {"method": "DELETE", "url": "List"}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        assert response.json()["entry"][0]["response"]["status"] == "403"
        assert {str(referral.id) for referral in referral_service.get_many()} == {resource_id}

    @pytest.mark.parametrize(
        ("url", "status", "code"),
        [
            ("List", "422", "invalid"),
            ("List?source:identifier=SRC-001", "404", "not-found"),
        ],
    )
    def test_delete_query_response_when_nothing_matches(
        self, client: TestClient, url: str, status: str, code: str
    ) -> None:
        response = client.post(
            "/fhir",
            json=_bundle({"request": {"method": "DELETE", "url": url}}),
            headers=FHIR_JSON,
        )

        assert response.status_code == 200
        entry = response.json()["entry"][0]
        assert entry["response"]["status"] == status
        assert entry["response"]["outcome"]["issue"][0]["code"] == code

    @pytest.mark.usefixtures("rejecting_exchange")
    @pytest.mark.parametrize(
        ("method", "event"),
        [("GET", Log.REFERRAL_QUERY_FAILED), ("DELETE", Log.REFERRALS_DELETE_FAILED)],
        ids=["query", "delete"],
    )
    def test_logs_a_rejected_exchange_in_a_query_entry_as_a_failed_operation(
        self, client: TestClient, method: str, event: LogEvent
    ) -> None:
        url = f"List?subject:identifier={TEST_PSEUDONYM_TOKEN}&source:identifier={TEST_SOURCE_ID}"
        with capture_records() as records:
            response = client.post(
                "/fhir", json=_bundle({"request": {"method": method, "url": url}}), headers=FHIR_JSON
            )

        assert response.json()["entry"][0]["response"]["status"] == "400"
        assert_event_emitted(records, event, represented_organization_identifier=TEST_URA, http_status=400)


_NO_RESOURCE = {"request": {"method": "POST", "url": "List"}}


def _wrong_ura_entry() -> dict[str, Any]:
    entry = _post_entry()
    entry["resource"]["extension"][0]["valueReference"]["identifier"]["system"] = "urn:wrong"
    return entry


def _wrong_device_entry() -> dict[str, Any]:
    entry = _post_entry()
    entry["resource"]["source"]["identifier"]["system"] = "urn:wrong"
    return entry


def _post_entry_with_invalid_token() -> dict[str, Any]:
    entry = _post_entry()
    entry["resource"]["subject"]["identifier"]["value"] = "not-a-token"
    return entry


class TestInvalidEntryLogging:
    @pytest.mark.parametrize(
        ("entry", "status"),
        [
            (_NO_RESOURCE, 422),
            (_wrong_ura_entry(), 400),
            ({"request": {"method": "GET", "url": "Patient"}}, 422),
        ],
        ids=["missing-resource", "wrong-ura-system", "unsupported-resource"],
    )
    def test_logs_a_rejected_entry(self, client: TestClient, entry: dict[str, Any], status: int) -> None:
        with capture_records() as records:
            response = client.post("/fhir", json=_bundle(entry), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == str(status)
        assert_event_emitted(
            records, Log.INVALID_REQUEST, represented_organization_identifier=TEST_URA, http_status=status
        )

    def test_logs_only_the_invalid_entries_of_a_mixed_bundle(self, client: TestClient) -> None:
        with capture_records() as records:
            response = client.post(
                "/fhir", json=_bundle(_post_entry(), _NO_RESOURCE, _wrong_ura_entry()), headers=FHIR_JSON
            )

        assert [e["response"]["status"] for e in response.json()["entry"]] == ["201", "422", "400"]
        assert len(records.for_event(Log.INVALID_REQUEST)) == 2

    @pytest.mark.parametrize("method", ["GET", "DELETE"])
    def test_keeps_the_subject_token_out_of_the_logs_of_a_rejected_entry(self, client: TestClient, method: str) -> None:
        entry = {"request": {"method": method, "url": "List?subject:identifier=urn:wrong|leaky-token-value"}}
        with capture_records("app") as records:
            response = client.post("/fhir", json=_bundle(entry), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == "422"
        assert "leaky-token-value" not in response.text
        assert_event_emitted(records, Log.INVALID_REQUEST, http_status=422)
        assert records.for_event(Log.REFERRAL_ACCESS_DENIED) == []
        assert not [entry for entry in records if "leaky-token-value" in json.dumps(entry.payload)]

    def test_keeps_the_requested_resource_out_of_the_logs_of_a_rejected_entry(self, client: TestClient) -> None:
        entry = {"request": {"method": "GET", "url": "LeakyResource?x=1"}}
        with capture_records("app") as records:
            response = client.post("/fhir", json=_bundle(entry), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == "422"
        assert_event_emitted(records, Log.INVALID_REQUEST, http_status=422)
        assert not [entry for entry in records if "LeakyResource" in json.dumps(entry.payload)]

    @pytest.mark.parametrize(
        "entry",
        [
            _NO_RESOURCE,
            {"request": {"method": "DELETE", "url": "List?subject:identifier=urn:wrong|token"}},
            _wrong_ura_entry(),
            _wrong_device_entry(),
            _post_entry_with_invalid_token(),
        ],
        ids=["missing-resource", "invalid-url-parameter", "invalid-ura", "invalid-device", "invalid-pseudonym"],
    )
    def test_reports_a_rejected_entry_with_the_logged_reason(self, client: TestClient, entry: dict[str, Any]) -> None:
        with capture_records("app") as records:
            response = client.post("/fhir", json=_bundle(entry), headers=FHIR_JSON)

        reported = response.json()["entry"][0]["response"]["outcome"]["issue"][0]["details"]["text"]
        logged = assert_event_emitted(records, Log.INVALID_REQUEST)
        assert reported == f"Bundle.entry.0: {logged.message['error_reason']}"
        assert "\n" not in reported
        assert "errors.pydantic.dev" not in reported

    @pytest.mark.usefixtures("rejecting_exchange")
    def test_logs_a_rejected_exchange_in_an_entry_only_as_a_failed_registration(self, client: TestClient) -> None:
        with capture_records() as records:
            response = client.post("/fhir", json=_bundle(_post_entry()), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == "400"
        assert len(records.for_event(Log.REFERRAL_REGISTRATION_FAILED)) == 1
        assert records.for_event(Log.INVALID_REQUEST) == []


class TestMetadata:
    def test_urls_follow_the_request(self, client: TestClient) -> None:
        response = client.get("/fhir/metadata?_format=json")

        assert response.status_code == 200
        body = response.json()
        assert body["url"] == "http://testserver/fhir/metadata"
        assert body["implementation"]["url"] == "http://testserver/fhir"
        assert body["implementation"]["description"]
