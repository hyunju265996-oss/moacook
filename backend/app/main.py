from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .routers import chat, recipes, cooking, profile

app = FastAPI(title="모아쿡 API (스캐폴드)")
for r in (chat, recipes, cooking, profile):
    app.include_router(r.router)


@app.get("/health")
def health():
    return {"ok": True}


# 앱 화면(app/index.html)을 같은 주소에서 열어 준다 → 화면이 /api/... 로 바로 호출할 수 있다.
# 반드시 API 라우트 등록 뒤에 둔다.
_APP = Path(__file__).resolve().parents[2] / "app"
if _APP.exists():
    app.mount("/", StaticFiles(directory=_APP, html=True), name="app")
