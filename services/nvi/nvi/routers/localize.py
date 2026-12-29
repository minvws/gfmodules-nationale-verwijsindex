from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends

from nvi.dependencies import get_pseudonym_referral_service
from nvi.models.auth.context import AuthContext
from nvi.models.auth.data import AuthorizationScope
from nvi.models.pseudonym import OprfPseudonym
from nvi.models.registrations import Registration
from nvi.routers.dependencies import require_scope
from nvi.services.pseudonym_referral_service import PseudonymReferralService

router = APIRouter(tags=["Localization"], prefix="/localize")


@router.post("")
def localize(
    pseudonym: Annotated[OprfPseudonym, Body()],
    pseudonym_referral_service: Annotated[PseudonymReferralService, Depends(get_pseudonym_referral_service)],
    ctx: Annotated[AuthContext, Depends(require_scope(AuthorizationScope.LOCALIZE))],
) -> Any:
    _, results = pseudonym_referral_service.localize(pseudonym, ctx.claims.ura_number)

    return [Registration.from_entity(r) for r in results]
