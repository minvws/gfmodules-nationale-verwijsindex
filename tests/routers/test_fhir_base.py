import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from gfmodules.logging import LogEvent
from gfmodules.logging.testing import assert_event_emitted, capture_records

from app.debug.crypto_service_api_client_mock import CryptoServiceApiClientMock
from app.logging.events import Log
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

    def test_keeps_the_subject_token_out_of_the_logs_of_a_rejected_entry(self, client: TestClient) -> None:
        entry = {"request": {"method": "DELETE", "url": "List?subject:identifier=urn:wrong|leaky-token-value"}}
        with capture_records("app") as records:
            response = client.post("/fhir", json=_bundle(entry), headers=FHIR_JSON)

        assert response.json()["entry"][0]["response"]["status"] == "422"
        assert_event_emitted(records, Log.INVALID_REQUEST, http_status=422)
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
