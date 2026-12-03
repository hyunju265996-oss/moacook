"""하이브리드 검색: 자체 DB 먼저 → 부족하면 외부 API → 중복 제거 → 알러지 제외.
외부 API가 실패해도 자체 DB 결과로 응답한다."""
import logging
from typing import Awaitable, Callable
from ..models import Recipe

log = logging.getLogger("moacook.search")
Provider = Callable[[str, int], Awaitable[list[Recipe]]]


def _key(r: Recipe) -> str:
    return "".join(r.title.split()).lower()


def filter_allergy(recipes: list[Recipe], user_allergens: set[str]) -> tuple[list[Recipe], list[str]]:
    """알러지 재료가 있는 레시피는 제외한다. 알러지 정보가 검증되지 않은 레시피는
    AI가 추정하지 않고 '확인 필요'로 표시해 돌려준다."""
    ok, unverified = [], []
    for r in recipes:
        if user_allergens & set(r.allergens):
            continue
        if user_allergens and not r.allergens_verified:
            unverified.append(r.id)
        ok.append(r)
    return ok, unverified


async def hybrid_search(
    query: str,
    own: Callable[[str, int], list[Recipe]],
    korean: Provider,
    global_: Provider,
    user_allergens: set[str] | None = None,
    limit: int = 10,
    is_korean: bool = True,
) -> dict:
    notes: list[str] = []
    try:
        results = list(own(query, limit))
    except Exception:
        results = []
        notes.append("internal_failed")
        log.warning("Internal recipe search failed")
    if len(results) < limit:
        ext = korean if is_korean else global_
        try:
            results += await ext(query, limit - len(results))
        except Exception:  # 네트워크·키·명세 오류 모두 자체 DB로 대체
            log.warning("External recipe provider failed")
            notes.append("external_failed")
    seen, merged = set(), []
    for r in results:                   # 자체 DB가 앞에 있으므로 중복 시 자체 DB 우선
        k = _key(r)
        if k not in seen:
            seen.add(k)
            merged.append(r)
    merged, unverified = filter_allergy(merged, user_allergens or set())
    return {"recipes": merged[:limit], "allergy_unverified": unverified, "notes": notes}
