"""농림축산식품 공공데이터 레시피 어댑터 (한식).

주의: 요청 URL·응답 필드명은 공공데이터포털/식품안전나라 명세로 아직 확인하지 못했습니다.
FIELD_MAP과 BASE_URL만 명세에 맞게 고치면 되도록 한곳에 모아 두었습니다. 키는 환경변수에서만 읽습니다.
"""
import httpx
from ..config import MAFRA_API_KEY, EXTERNAL_TIMEOUT
from ..models import Recipe

BASE_URL = "https://example.invalid/mafra/recipe"   # TODO: 명세 확인 후 교체
FIELD_MAP = {  # 외부 필드 → 내부 필드 (미검증 가정)
    "id": "RECIPE_ID",
    "title": "RECIPE_NM_KO",
    "minutes": "COOKING_TIME",
}
name = "mafra"


def to_recipe(raw: dict) -> Recipe | None:
    try:
        return Recipe(
            id=str(raw[FIELD_MAP["id"]]),
            title=raw[FIELD_MAP["title"]],
            source_type="mafra",
            cook_minutes=_minutes(raw.get(FIELD_MAP["minutes"])),
            license="공공누리(이용 조건은 제공기관 명세 확인)",
        )
    except (KeyError, ValueError):
        return None


def _minutes(v) -> int | None:
    if v is None:
        return None
    digits = "".join(c for c in str(v) if c.isdigit())
    return int(digits) if digits else None


async def search(query: str, limit: int = 10) -> list[Recipe]:
    if not MAFRA_API_KEY:
        return []
    async with httpx.AsyncClient(timeout=EXTERNAL_TIMEOUT) as c:
        r = await c.get(BASE_URL, params={"serviceKey": MAFRA_API_KEY, "q": query, "rows": limit})
        r.raise_for_status()
        rows = r.json().get("items", [])
    return [x for x in map(to_recipe, rows) if x][:limit]
