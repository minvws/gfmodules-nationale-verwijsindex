from nvi.models.pseudonym import OprfPseudonym
from nvi.services.exceptions import PseudonymError
from nvi.utils.fhir import decode_url_safe_token


def decode_pseudonym_token(token: str, field: str) -> OprfPseudonym:
    try:
        data = decode_url_safe_token(token)
        return OprfPseudonym(pseudonym=data["evaluated_output"], oprf_key=data["blind_factor"])
    except Exception as exc:
        raise PseudonymError(f"Invalid pseudonym in {field}") from exc
