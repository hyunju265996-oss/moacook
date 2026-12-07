import asyncio

from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool
from ..services.recipes import hybrid_search
from ..adapters import mafra, spoonacular
from .. import store

router = APIRouter(prefix="/api/recipes", tags=["recipes"])


@router.get("/search")
async def search(q: str = Query(min_length=1), korean: bool = True, limit: int = 10,
                 include_details: bool = False):
    result = await hybrid_search(q, store.search_own, mafra.search, spoonacular.search,
                                 user_allergens=set(), limit=limit, is_korean=korean)
    if include_details:
        recipes = result["recipes"][:20]
        summaries = [r.id for r in recipes if not r.steps]
        full = await asyncio.gather(*(run_in_threadpool(store.get, rid) for rid in summaries),
                                    return_exceptions=True)
        details = {r.id: r for r in full if r and not isinstance(r, BaseException)}
        result["recipes"] = [details.get(r.id, r) for r in recipes]
    return result


@router.get("/by-ingredients")
def by_ingredients(items: str = Query(min_length=1, description="쉼표로 구분: 두부,계란"),
                   exclude_allergens: str = "", limit: int = Query(10, ge=1, le=50)):
    """재료가 많이 맞는 순. 알러지 제외는 '추정' 기준이므로 verified 여부는 상세에서 확인한다."""
    names = [x.strip() for x in items.split(",") if x.strip()]
    exc = [x.strip() for x in exclude_allergens.split(",") if x.strip()]
    return {"items": names, "recipes": store.by_ingredients(names, exc, limit)}


@router.get("/photo")
def photo(title: str = Query(min_length=2, max_length=60)):
    """사진이 없는 기본 레시피를 위해, 같은(또는 비슷한) 이름의 서버 레시피 사진을 찾아 준다."""
    try:
        found = store.photo_for(title)
    except Exception:
        found = None
    return {"photo": found}


@router.get("/{rid}")
def detail(rid: str):
    r = store.get(rid)
    if not r:
        raise HTTPException(404, "레시피를 찾을 수 없어요")
    return r


@router.get("/{rid}/steps")
def steps(rid: str):
    return detail(rid).steps


@router.get("/{rid}/images")
def images(rid: str):
    # 라이선스 확인이 끝난 이미지만 내려준다
    return [s for s in detail(rid).steps if s.image_url]


@router.post("/{rid}/save")
def save(rid: str):
    detail(rid)
    return {"saved": True}   # TODO: 인증 + saved_recipes insert
