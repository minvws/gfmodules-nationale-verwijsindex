import logging
from typing import Annotated, Any, Self

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.auth.data import AuthorizationScope
from app.models.ura import UraNumber

logger = logging.getLogger(__name__)

URA_TYPE = "ura"


class AuthHeaders(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    oin: Annotated[str, Field(alias="x-gf-act-sub")]  # org acting on behalf of main
    acting_organization_name: Annotated[str, Field(alias="x-gf-act-cn")]
    source_id: Annotated[str | None, Field(alias="x-gf-source-id", default=None)]
    ura: Annotated[str, Field(alias="x-gf-sub")]  # main org
    audience: Annotated[str, Field(alias="x-gf-audience")]
    scope: Annotated[list[AuthorizationScope], Field(alias="x-gf-scope")]
    cert_type: Annotated[str, Field(alias="x-gf-cert-type")]
    organization_name: Annotated[str, Field(alias="x-gf-organization-name")]

    @field_validator("ura", mode="before")
    @classmethod
    def validate_ura_number(cls, data: str) -> str:
        # The represented organization is an external id (ura:<URA>) or, from older tokens, a bare URA number
        identifier = data
        if isinstance(data, str) and ":" in data:
            identifier_type, _, identifier = data.partition(":")
            if identifier_type != URA_TYPE:
                raise ValueError(f"Invalid URA Number in header: {data}")
        try:
            ura_number = UraNumber(identifier)
        except ValueError as e:
            raise ValueError(f"Invalid URA Number in header: {data}") from e

        return ura_number.value

    @field_validator("scope", mode="before")
    @classmethod
    def parse_scope(cls, data: Any) -> list[AuthorizationScope]:
        """Keep the scopes this service knows about and ignore the rest."""
        if isinstance(data, str):
            entries: list[Any] = data.split()
        elif isinstance(data, list):
            entries = data
        else:
            entries = []

        granted = []
        for entry in entries:
            try:
                granted.append(AuthorizationScope(entry))
            except ValueError:
                logger.debug("ignoring scope %s, not a scope of this service", entry)

        if not granted:
            raise ValueError("x-gf-scope must hold at least one known scope")

        return granted

    @classmethod
    def from_request(cls, req: Request) -> Self:
        headers = req.headers
        data: dict[str, Any] = {}
        # A header is optional exactly when its field declares a default, so this cannot
        # drift out of step with the field definitions above.
        for name, field in cls.model_fields.items():
            header_name = field.alias or name
            value = headers.get(header_name)

            if field.is_required() and value is None:
                raise ValueError(f"{header_name} is required for {cls.__name__}")

            data[name] = value

        return cls(**data)
