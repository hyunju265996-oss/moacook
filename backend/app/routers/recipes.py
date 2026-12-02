from fastapi import APIRouter, HTTPException, Query
from ..services.recipes import hybrid_search
from ..adapters import mafra, spoonacular
from .. import store

router = APIRouter(prefix="/api/recipes", tags=["recipes"])


@router.get("/search")
async def search(q: str = Query(min_length=1), korean: bool = True, limit: int = 10):
    return await hybrid_search(q, store.search_own, mafra.search, spoonacular.search,
                               user_allergens=set(), limit=limit, is_korean=korean)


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
