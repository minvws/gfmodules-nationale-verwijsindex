import logging
from typing import Annotated, Any

from fastapi import Query
from pydantic import BaseModel, ConfigDict, ValidateAs, field_validator
from pydantic.dataclasses import dataclass

from app.models.fhir.elements import Identifier
from app.models.fhir.resources.data import (
    DEVICE_SYSTEM,
    PSEUDONYM_SYSTEM,
)
from app.models.pseudonym import OprfPseudonym
from app.services.exceptions import PseudonymError
from app.services.fhir.pseudonym_token import decode_pseudonym_token

logger = logging.getLogger(__name__)


SUBJECT_IDENTIFIER_PARAM = "subject:identifier"
DEVICE_IDENTIFIER_PARAM = "source:identifier"
CODE_PARAM = "code"
COUNT_PARAM = "_count"
OFFSET_PARAM = "_offset"

_VALIDATION_CONFIG = ConfigDict(extra="forbid", hide_input_in_errors=True)


def _create_openapi_examples(system: str) -> dict[str, Any]:
    return {
        "[code]": {
            "value": "[code]",
            "description": "the value of [code] matches a Coding.code or Identifier.value irrespective of the value of the system property",
        },
        "[system]|[code]": {
            "value": f"{system}|[code]",
            "description": "the value of [code] matches a Coding.code or Identifier.value, and the value of [system] matches the system property of the Identifier or Coding",
        },
        "|[code]": {
            "value": "|[code]",
            "description": "the value of [code] matches a Coding.code or Identifier.value, and the Coding/Identifier has no system property (supported action but not applicable in our implementation since all our identifiers have a system, will not return any results)",
        },
        "[system]|": {
            "value": f"{system}|",
            "description": "any element where the value of [system] matches the system property of the Identifier or Coding (supported action but not applicable in our implementation since all our identifiers have a system, functions identically to leaving the field blank)",
        },
    }


def _subject_from_query(value: str) -> OprfPseudonym:
    try:
        return decode_pseudonym_token(value, SUBJECT_IDENTIFIER_PARAM)
    except PseudonymError as e:
        raise ValueError(str(e)) from e


class LocalizationListParams(BaseModel):
    model_config = _VALIDATION_CONFIG

    subject: Annotated[OprfPseudonym, ValidateAs(str, _subject_from_query)] | None = Query(
        alias=SUBJECT_IDENTIFIER_PARAM,
        openapi_examples=_create_openapi_examples(PSEUDONYM_SYSTEM),
        default=None,
    )
    source: str | None = Query(
        alias=DEVICE_IDENTIFIER_PARAM,
        openapi_examples=_create_openapi_examples(DEVICE_SYSTEM),
        default=None,
    )
    code: str | None = Query(
        alias=CODE_PARAM,
        default=None,
        deprecated=True,
        description="Data domain. Deprecated: accepted for backwards compatibility, but ignored",
    )

    @field_validator("subject", mode="before")
    @classmethod
    def validate_subject(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            identifier = Identifier.from_query(query=value, system=PSEUDONYM_SYSTEM)
            logger.debug("Validated subject identifier with system: %s", identifier.system)
        except ValueError as e:
            raise ValueError(f"Invalid subject identifier: {e}")
        if not identifier.system or not identifier.value:
            # If system is left out e.g. "|12345" we don't return anything since our identifiers should always have a system: see https://r4.fhir.space/search.html#token
            return None
        return identifier.value

    @field_validator("source", mode="before")
    @classmethod
    def validate_source(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            identifier = Identifier.from_query(query=value, system=DEVICE_SYSTEM)
            logger.debug("Validated source identifier: %r", identifier)
        except ValueError as e:
            raise ValueError(f"Invalid source identifier: {e}")
        if not identifier.system or not identifier.value:
            return None
        return identifier.value


@dataclass(frozen=True, config=_VALIDATION_CONFIG)
class LocalizeSearch:
    subject: OprfPseudonym
    count: int | None
    offset: int


@dataclass(frozen=True, config=_VALIDATION_CONFIG)
class OwnRegistrationsSearch:
    subject: OprfPseudonym | None
    source: str | None
    count: int | None
    offset: int


type ListSearch = LocalizeSearch | OwnRegistrationsSearch


class LocalizationListSearchParams(LocalizationListParams):
    """Search parameters for a List search, which also controls the page that is returned."""

    count: int | None = Query(
        alias=COUNT_PARAM,
        default=None,
        ge=1,
        description="Number of entries per page. Defaults to and is capped by the configured page sizes",
    )
    offset: int = Query(
        alias=OFFSET_PARAM,
        default=0,
        ge=0,
        description="Number of entries to skip before the first entry of the page",
    )

    def to_search(self) -> ListSearch:
        """Only a subject without a source requests localization, regardless of paging."""
        if self.subject is not None and self.source is None:
            return LocalizeSearch(subject=self.subject, count=self.count, offset=self.offset)
        return OwnRegistrationsSearch(subject=self.subject, source=self.source, count=self.count, offset=self.offset)
