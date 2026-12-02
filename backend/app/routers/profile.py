from fastapi import APIRouter
from ..models import AllergyList

router = APIRouter(prefix="/api/profile", tags=["profile"])
_ALG: dict[str, list[str]] = {}    # TODO: user_allergies + 인증(auth.uid)


@router.get("/allergies")
def get_allergies():
    return {"allergens": _ALG.get("me", [])}


@router.put("/allergies")
def put_allergies(body: AllergyList):
    _ALG["me"] = sorted(set(body.allergens))
    return {"allergens": _ALG["me"]}


@router.get("/history")
def history():
    return []
