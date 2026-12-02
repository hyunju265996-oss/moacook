from fastapi import FastAPI
from .routers import chat, recipes, cooking, profile

app = FastAPI(title="모아쿡 API (스캐폴드)")
for r in (chat, recipes, cooking, profile):
    app.include_router(r.router)


@app.get("/health")
def health():
    return {"ok": True}
