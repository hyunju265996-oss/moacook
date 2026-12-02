import uuid
from fastapi import APIRouter, HTTPException
from ..models import ProgressUpdate, Question
from .. import store

router = APIRouter(prefix="/api/cooking", tags=["cooking"])
SESSIONS: dict[str, dict] = {}     # TODO: cooking_sessions 테이블로 교체


@router.post("/start")
def start(recipe_id: str, servings: int | None = None):
    if not store.get(recipe_id):
        raise HTTPException(404, "레시피를 찾을 수 없어요")
    sid = str(uuid.uuid4())
    SESSIONS[sid] = {"recipe_id": recipe_id, "servings": servings, "current_step": 1, "status": "active"}
    return {"session_id": sid, **SESSIONS[sid]}


@router.patch("/{sid}/progress")
def progress(sid: str, body: ProgressUpdate):
    s = SESSIONS.get(sid) or _404()
    total = len(store.get(s["recipe_id"]).steps)
    s["current_step"] = min(body.current_step, total)
    return s


@router.post("/{sid}/question")
def question(sid: str, body: Question):
    s = SESSIONS.get(sid) or _404()
    r = store.get(s["recipe_id"])
    step = next((x for x in r.steps if x.no == s["current_step"]), None)
    # TODO: pgvector 검색 + LLM. 현재는 현재 단계 본문을 근거로 돌려주는 자리표시자.
    return {"answer": None, "grounds": [step.body] if step else [], "resume_step": s["current_step"]}


@router.post("/{sid}/complete")
def complete(sid: str):
    s = SESSIONS.get(sid) or _404()
    s["status"] = "done"
    return s


def _404():
    raise HTTPException(404, "진행 중인 요리를 찾을 수 없어요")
