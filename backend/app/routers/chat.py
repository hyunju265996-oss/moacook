from fastapi import APIRouter
from ..models import ChatRequest
from ..services.rag import build_context
from .. import store

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
def chat(req: ChatRequest):
    recipe = store.get(req.recipe_id) if req.recipe_id else None
    ctx = build_context(recipe, req.current_step, chunks=[])
    # TODO: 임베딩 검색 → LLM 호출(LLM_API_KEY는 서버 환경변수) → A2UI surfaces JSON 반환
    return {"context": ctx, "surfaces": [], "grounded": bool(ctx)}
