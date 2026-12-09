import time
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from .routers import chat, recipes, cooking, profile, community

app = FastAPI(title="모아쿡 API")
app.add_middleware(GZipMiddleware, minimum_size=1024)
# GitHub Pages로 올린 앱 사본도 이 서버(레시피 DB·AI·커뮤니티)를 쓸 수 있게 허용
app.add_middleware(CORSMiddleware, allow_origins=["https://hyunju265996-oss.github.io"], allow_methods=["*"], allow_headers=["*"], max_age=86400)
for r in (chat, recipes, cooking, profile, community):
    app.include_router(r.router)


_IMG_HOSTS = {"www.foodsafetykorea.go.kr", "foodsafetykorea.go.kr"}
_img_cache: dict[str, tuple[bytes, str]] = {}
_img_miss: dict[str, float] = {}


@app.get("/api/img")
async def img(u: str):
    """식품안전나라 사진을 서버가 대신 받아 준다(http 주소·핫링크·혼합 콘텐츠 문제 방지). 허용 호스트만."""
    from urllib.parse import urlparse
    pu = urlparse(u)
    if pu.scheme not in ("http", "https") or pu.hostname not in _IMG_HOSTS:
        raise HTTPException(400, "허용되지 않은 주소예요")
    if u in _img_miss and time.time() - _img_miss[u] < 300:
        raise HTTPException(404, "사진이 없어요")
    if u not in _img_cache:
        r = None
        for _ in range(2):                       # 일시 오류는 한 번 더 시도
            try:
                async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
                    r = await c.get(u)
                if r.status_code == 200:
                    break
            except httpx.HTTPError:
                r = None
        if r is None:
            raise HTTPException(502, "사진을 가져오지 못했어요")
        ct = r.headers.get("content-type", "")
        if r.status_code != 200 or not ct.startswith("image/") or len(r.content) > 3_000_000:
            _img_miss[u] = time.time()
            raise HTTPException(404, "사진이 없어요")
        if len(_img_cache) > 500:
            _img_cache.clear()
        _img_cache[u] = (r.content, ct)
    b, ct = _img_cache[u]
    return Response(b, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/health")
def health():
    from .services import llm
    return {"ok": True, "llm": llm.enabled()}


@app.get("/health/food-safety")
async def health_food_safety():
    from . import config
    from .adapters import mafra
    from .services import limits

    if not config.MAFRA_API_KEY:
        return {"configured": False, "ok": False, "status": "missing_key"}
    if not limits.allow_key("food-safety-check", 4):
        return {"configured": True, "ok": False, "status": "retry_later"}
    try:
        rows = await mafra.fetch_rows(None, 1)
    except ValueError:
        return {"configured": True, "ok": False, "status": "invalid_response"}
    except httpx.HTTPError:
        return {"configured": True, "ok": False, "status": "connection_failed"}
    return {"configured": True, "ok": bool(rows), "status": "connected" if rows else "no_recipe_data"}


@app.get("/health/agrifood")
async def health_agrifood(q: str = "김치찌개"):
    """농식품 레시피 API 진단: 키·IP 허용 여부, 전체 레시피 수, 메뉴 검색 결과(키 값은 싣지 않음)."""
    from . import config
    from .adapters import agrifood
    from .services import limits

    if not agrifood.configured():
        missing = [n for n, v in (("AGRIFOOD_BASIC_KEY", config.AGRIFOOD_BASIC_KEY),
                                  ("AGRIFOOD_INGREDIENT_KEY", config.AGRIFOOD_INGREDIENT_KEY),
                                  ("AGRIFOOD_STEP_KEY", config.AGRIFOOD_STEP_KEY)) if not v]
        return {"configured": False, "ok": False, "status": "missing_key", "missing": missing}
    if not limits.allow_key("agrifood-check", 6):
        return {"configured": True, "ok": False, "status": "retry_later"}
    try:
        rows = await agrifood.load_basic()
    except ValueError as e:
        return {"configured": True, "ok": False, "status": "rejected", "why": str(e),
                "sample": await agrifood.probe_sample()}
    except httpx.HTTPError as e:
        return {"configured": True, "ok": False, "status": "connection_failed", "why": type(e).__name__,
                "sample": await agrifood.probe_sample()}
    q = q[:20]
    hits = agrifood.match(rows, q, 5)
    first = None
    if hits:
        try:
            r = await agrifood.detail(hits[0])
            first = {"title": hits[0]["RECIPE_NM_KO"], "usable": bool(r),
                     "ingredients": len(r.ingredients) if r else 0, "steps": len(r.steps) if r else 0}
        except Exception as e:
            first = {"title": hits[0]["RECIPE_NM_KO"], "error": str(e) if isinstance(e, ValueError) else type(e).__name__}
    return {"configured": True, "ok": bool(rows), "total": len(rows), "query": q,
            "matches": [h["RECIPE_NM_KO"] for h in hits], "first": first, "fields": agrifood.last_fields}


@app.get("/health/llm")
async def health_llm():
    """AI 연결 진단: 아주 짧은 질문을 한 번 보내 성공/실패 이유를 알려 준다(키 값은 절대 싣지 않음)."""
    from .services import llm, limits
    from . import config
    if not llm.enabled():
        return {"ok": False, "why": "LLM_API_KEY 또는 LLM_MODEL 이 비어 있어요", "provider": config.LLM_PROVIDER, "model": config.LLM_MODEL or None}
    if not limits.allow_key("llm-check", 4):
        return {"ok": False, "why": "잠시 후 다시 확인해 주세요"}
    models = None
    try:
        import httpx
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(config.LLM_BASE_URL.rstrip("/") + "/models", headers={"Authorization": f"Bearer {config.LLM_API_KEY}"})
            models = [m.get("id") for m in r.json().get("data", [])][:40] if r.status_code == 200 else f"models http {r.status_code}"
    except Exception as e:
        models = f"models error {type(e).__name__}"
    raw = await llm.complete('JSON 객체 하나만 출력해: {"answer":"안녕"}', "인사해줘")
    d = llm.parse_json(raw)
    why = "" if d else (llm.last_error["msg"] or ("JSON 파싱 실패: " + (raw or "")[:80]))
    return {"ok": bool(d), "why": why, "provider": config.LLM_PROVIDER, "model": llm.model(), "configured_model": config.LLM_MODEL, "models": models, "base": config.LLM_BASE_URL if config.LLM_PROVIDER != "anthropic" else "anthropic"}


# 앱 화면(app/index.html)을 같은 주소에서 열어 준다 → 화면이 /api/... 로 바로 호출할 수 있다.
# 반드시 API 라우트 등록 뒤에 둔다.
_APP = Path(__file__).resolve().parents[2] / "app"
class AppFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # HTML should revalidate so returning users see the deployed interface.
        if path in (".", "index.html") or response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-cache"
        return response


if _APP.exists():
    app.mount("/", AppFiles(directory=_APP, html=True), name="app")
