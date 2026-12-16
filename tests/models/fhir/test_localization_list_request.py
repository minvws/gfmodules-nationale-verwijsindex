import base64
import json

import pytest
from pydantic import ValidationError

from app.models.fhir.resources.data import DEVICE_SYSTEM, PSEUDONYM_SYSTEM
from app.models.fhir.resources.localization_list.request import (
    LocalizationListParams,
    LocalizationListSearchParams,
    LocalizeSearch,
    OwnRegistrationsSearch,
)
from app.models.pseudonym import OprfPseudonym
from app.services.exceptions import PseudonymError
from tests.conftest import TEST_PSEUDONYM_TOKEN


@pytest.mark.parametrize("model", [LocalizationListParams, LocalizationListSearchParams])
@pytest.mark.parametrize("value", [TEST_PSEUDONYM_TOKEN, f"{PSEUDONYM_SYSTEM}|{TEST_PSEUDONYM_TOKEN}"])
def test_subject_is_validated_and_decoded(model: type[LocalizationListParams], value: str) -> None:
    params = model.model_validate({"subject:identifier": value})

    assert params.subject == OprfPseudonym(pseudonym="JWE", oprf_key="BF")


@pytest.mark.parametrize("value", [None, "", f"{PSEUDONYM_SYSTEM}|", "|value"])
def test_existing_subject_normalization_is_preserved(value: str | None) -> None:
    data = {} if value is None else {"subject:identifier": value}

    assert LocalizationListParams.model_validate(data).subject is None


@pytest.mark.parametrize("source", [None, "", f"{DEVICE_SYSTEM}|"])
def test_paged_subject_search_without_an_effective_source_localizes(source: str | None) -> None:
    params = LocalizationListSearchParams.model_validate(
        {"subject:identifier": TEST_PSEUDONYM_TOKEN, "source:identifier": source, "_count": "1", "_offset": "2"}
    )

    search = params.to_search()
    assert isinstance(search, LocalizeSearch)
    assert search.subject == OprfPseudonym(pseudonym="JWE", oprf_key="BF")
    assert (search.count, search.offset) == (1, 2)


def test_localization_requires_a_subject() -> None:
    with pytest.raises(ValidationError, match="subject"):
        LocalizeSearch(subject=None, count=None, offset=0)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "query",
    [
        {},
        {"_count": "2"},
        {"subject:identifier": ""},
        {"subject:identifier": f"{PSEUDONYM_SYSTEM}|"},
        {"source:identifier": "SRC-001"},
        {"subject:identifier": TEST_PSEUDONYM_TOKEN, "source:identifier": "SRC-001"},
    ],
)
def test_search_for_own_registrations(query: dict[str, str]) -> None:
    params = LocalizationListSearchParams.model_validate(query)

    search = params.to_search()
    assert isinstance(search, OwnRegistrationsSearch)
    assert (search.subject, search.source) == (params.subject, params.source)


@pytest.mark.parametrize(
    "token",
    [
        "distinctive-invalid-token!!!",
        base64.urlsafe_b64encode(json.dumps({"evaluated_output": "JWE"}).encode()).decode(),
    ],
)
def test_invalid_pseudonym_is_a_validation_error_without_input(token: str) -> None:
    with pytest.raises(ValidationError, match="subject:identifier") as error:
        LocalizationListParams.model_validate({"subject:identifier": token})

    assert token not in str(error.value)
    assert isinstance(error.value.errors()[0]["ctx"]["error"].__cause__, PseudonymError)


def test_unknown_subject_system_remains_invalid() -> None:
    with pytest.raises(ValidationError, match="Invalid subject identifier"):
        LocalizationListParams.model_validate({"subject:identifier": f"wrong-system|{TEST_PSEUDONYM_TOKEN}"})
