"""Spoonacular 어댑터 (해외 레시피). 키는 환경변수에서만 읽습니다.
엔드포인트/필드는 공식 문서 기준으로 작성했으나 실제 호출로 검증하지 않았습니다."""
import httpx
from ..config import SPOONACULAR_API_KEY, EXTERNAL_TIMEOUT
from ..models import Recipe

BASE_URL = "https://api.spoonacular.com/recipes/complexSearch"
name = "spoonacular"


def to_recipe(raw: dict) -> Recipe | None:
    if "id" not in raw or "title" not in raw:
        return None
    return Recipe(
        id=str(raw["id"]),
        title=raw["title"],
        source_type="spoonacular",
        cook_minutes=raw.get("readyInMinutes"),
        servings=raw.get("servings"),
        license="Spoonacular 이용약관(출처 표기 필요)",
    )


async def search(query: str, limit: int = 10) -> list[Recipe]:
    if not SPOONACULAR_API_KEY:
        return []
    async with httpx.AsyncClient(timeout=EXTERNAL_TIMEOUT) as c:
        r = await c.get(BASE_URL, params={"apiKey": SPOONACULAR_API_KEY, "query": query, "number": limit})
        r.raise_for_status()
        rows = r.json().get("results", [])
    return [x for x in map(to_recipe, rows) if x]
