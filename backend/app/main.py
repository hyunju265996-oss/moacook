from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from .routers import chat, recipes, cooking, profile

app = FastAPI(title="모아쿡 API (스캐폴드)")
for r in (chat, recipes, cooking, profile):
    app.include_router(r.router)


_IMG_HOSTS = {"www.foodsafetykorea.go.kr", "foodsafetykorea.go.kr"}
_img_cache: dict[str, tuple[bytes, str]] = {}


@app.get("/api/img")
async def img(u: str):
    """식품안전나라 사진을 서버가 대신 받아 준다(http 주소·핫링크·혼합 콘텐츠 문제 방지). 허용 호스트만."""
    from urllib.parse import urlparse
    pu = urlparse(u)
    if pu.scheme not in ("http", "https") or pu.hostname not in _IMG_HOSTS:
        raise HTTPException(400, "허용되지 않은 주소예요")
    if u not in _img_cache:
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=True) as c:
                r = await c.get(u)
        except httpx.HTTPError:
            raise HTTPException(502, "사진을 가져오지 못했어요")
        ct = r.headers.get("content-type", "")
        if r.status_code != 200 or not ct.startswith("image/"):
            raise HTTPException(404, "사진이 없어요")
        if len(_img_cache) > 500:
            _img_cache.clear()
        _img_cache[u] = (r.content, ct)
    b, ct = _img_cache[u]
    return Response(b, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/health")
def health():
    return {"ok": True}


# 앱 화면(app/index.html)을 같은 주소에서 열어 준다 → 화면이 /api/... 로 바로 호출할 수 있다.
# 반드시 API 라우트 등록 뒤에 둔다.
_APP = Path(__file__).resolve().parents[2] / "app"
if _APP.exists():
    app.mount("/", StaticFiles(directory=_APP, html=True), name="app")
