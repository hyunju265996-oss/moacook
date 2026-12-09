"""한국어 레시피 공급원 묶음: 식품안전나라(사진 있음) + 농식품 레시피(사진 없음, 집밥 메뉴 보충).
둘 중 하나만 실패하면 나머지 결과를 쓰고, 둘 다 실패해야 예외를 낸다."""
import asyncio
import logging
from . import mafra, agrifood

log = logging.getLogger("moacook.korean")


async def search(query: str, limit: int = 10):
    res = await asyncio.gather(mafra.search(query, limit), agrifood.search(query, limit), return_exceptions=True)
    ok = [r for r in res if not isinstance(r, BaseException)]
    for name, r in zip(("food_safety", "agrifood"), res):
        if isinstance(r, BaseException):
            log.warning("%s recipe lookup failed: %s", name, type(r).__name__)
    if not ok:
        raise res[0]
    out, seen = [], set()
    for r in [x for lst in ok for x in lst]:          # 식품안전나라 먼저(사진이 있어서)
        k = "".join(r.title.split())
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out[:limit]
