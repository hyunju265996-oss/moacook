import time
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field
from ..services import community as cm, limits
from .chat import _ip

router = APIRouter(prefix="/api/community", tags=["community"])


class PostIn(BaseModel):
    nickname: str = Field(min_length=2, max_length=12)
    title: str = Field(min_length=1, max_length=60)
    body: str = Field(min_length=1, max_length=1000)


class CommentIn(BaseModel):
    nickname: str = Field(min_length=2, max_length=12)
    body: str = Field(min_length=1, max_length=400)


def _call(fn, *a):
    """Supabase 오류는 메모리 저장소로 한 번 대신 처리한다."""
    b = cm.backend()
    try:
        return fn(b, *a), b.persistent
    except RuntimeError:
        if b is cm._mem:
            raise HTTPException(503, "커뮤니티를 잠시 쓸 수 없어요")
        cm.mark_down()
        b = cm.backend()
        return fn(b, *a), b.persistent


def _out(p: dict, dev: str, comments=None):
    ts = p["created_at"]
    o = {"id": p["id"], "nickname": p["nickname"], "title": p.get("title"), "body": p.get("body"),
         "created_at": ts, "mine": p["device"] == dev}
    if "comments" in p:
        o["comments"] = p["comments"]
    return o


@router.get("/posts")
def list_posts(x_device: str = Header(default=""), limit: int = 30):
    dev = cm.dev_hash(x_device)
    rows, persistent = _call(lambda b: b.list_posts(max(1, min(limit, 50))))
    return {"persistent": persistent, "posts": [_out(p, dev) for p in rows]}


@router.get("/posts/{pid}")
def get_post(pid: str, x_device: str = Header(default="")):
    dev = cm.dev_hash(x_device)
    (p, cs), persistent = _call(lambda b: b.get_post(pid))
    if not p:
        raise HTTPException(404, "글을 찾을 수 없어요")
    return {"persistent": persistent, "post": _out(p, dev),
            "comments": [{"id": c["id"], "nickname": c["nickname"], "body": c["body"],
                          "created_at": c["created_at"], "mine": c["device"] == dev} for c in cs]}


@router.post("/posts")
def add_post(body: PostIn, request: Request, x_device: str = Header(default="")):
    if len(x_device) < 8:
        raise HTTPException(400, "기기 정보가 필요해요")
    if not limits.allow_key("post:" + _ip(request), 4):
        raise HTTPException(429, "글을 너무 빨리 올리고 있어요. 잠시 뒤에 다시 해주세요.")
    nick, title, text = cm.clean(body.nickname, 12), cm.clean(body.title, 60), cm.clean(body.body, 1000)
    if len(nick) < 2 or not title or not text:
        raise HTTPException(422, "닉네임·제목·내용을 확인해 주세요")
    p, persistent = _call(lambda b: b.add_post(nick, cm.dev_hash(x_device), title, text))
    return {"persistent": persistent, "post": _out(p, cm.dev_hash(x_device))}


@router.post("/posts/{pid}/comments")
def add_comment(pid: str, body: CommentIn, request: Request, x_device: str = Header(default="")):
    if len(x_device) < 8:
        raise HTTPException(400, "기기 정보가 필요해요")
    if not limits.allow_key("cmt:" + _ip(request), 8):
        raise HTTPException(429, "댓글을 너무 빨리 달고 있어요. 잠시 뒤에 다시 해주세요.")
    nick, text = cm.clean(body.nickname, 12), cm.clean(body.body, 400)
    if len(nick) < 2 or not text:
        raise HTTPException(422, "닉네임·내용을 확인해 주세요")
    c, _ = _call(lambda b: b.add_comment(pid, nick, cm.dev_hash(x_device), text))
    if not c:
        raise HTTPException(404, "글을 찾을 수 없어요")
    return {"comment": {"id": c["id"], "nickname": c["nickname"], "body": c["body"], "created_at": c["created_at"], "mine": True}}


@router.delete("/posts/{pid}")
def del_post(pid: str, x_device: str = Header(default="")):
    ok, _ = _call(lambda b: b.del_post(pid, cm.dev_hash(x_device)))
    if not ok:
        raise HTTPException(403, "내가 쓴 글만 지울 수 있어요")
    return {"deleted": True}


@router.delete("/comments/{cid}")
def del_comment(cid: str, x_device: str = Header(default="")):
    ok, _ = _call(lambda b: b.del_comment(cid, cm.dev_hash(x_device)))
    if not ok:
        raise HTTPException(403, "내가 쓴 댓글만 지울 수 있어요")
    return {"deleted": True}
