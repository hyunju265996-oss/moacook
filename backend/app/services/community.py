"""커뮤니티 저장소. Supabase 테이블이 있으면 거기에, 없거나 오류면 서버 메모리에 저장한다(재시작하면 사라짐)."""
import hashlib
import re
import time
import uuid
import httpx
from .. import config

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean(s: str, n: int) -> str:
    return _CTRL.sub("", (s or "")).strip()[:n]


def dev_hash(dev: str) -> str:
    return hashlib.sha256(("moacook:" + (dev or "")).encode()).hexdigest()[:24]


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class MemoryCommunity:
    persistent = False

    def __init__(self):
        self.posts: dict[str, dict] = {}
        self.comments: list[dict] = []

    def list_posts(self, limit):
        rows = sorted(self.posts.values(), key=lambda p: p["created_at"], reverse=True)[:limit]
        return [{**p, "comments": sum(1 for c in self.comments if c["post_id"] == p["id"])} for p in rows]

    def get_post(self, pid):
        p = self.posts.get(pid)
        return (p, [c for c in self.comments if c["post_id"] == pid]) if p else (None, [])

    def add_post(self, nick, dev, title, body):
        p = {"id": str(uuid.uuid4()), "nickname": nick, "device": dev, "title": title, "body": body, "created_at": _now()}
        self.posts[p["id"]] = p
        return p

    def add_comment(self, pid, nick, dev, body):
        if pid not in self.posts:
            return None
        c = {"id": str(uuid.uuid4()), "post_id": pid, "nickname": nick, "device": dev, "body": body, "created_at": _now()}
        self.comments.append(c)
        return c

    def del_post(self, pid, dev):
        p = self.posts.get(pid)
        if p and p["device"] == dev:
            del self.posts[pid]
            self.comments = [c for c in self.comments if c["post_id"] != pid]
            return True
        return False

    def del_comment(self, cid, dev):
        n = len(self.comments)
        self.comments = [c for c in self.comments if not (c["id"] == cid and c["device"] == dev)]
        return len(self.comments) < n


class SupabaseCommunity:
    persistent = True

    def __init__(self, url, key, client=None):
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "return=representation"}
        self.c = client or httpx.Client(timeout=10)

    def _do(self, method, table, **kw):
        r = self.c.request(method, f"{self.base}/{table}", headers=self.h, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:160]}")
        return r.json() if r.text else []

    @staticmethod
    def _ts(s):
        return s

    def list_posts(self, limit):
        rows = self._do("GET", "community_posts", params={"select": "*,community_comments(count)", "order": "created_at.desc", "limit": limit})
        return [{**{k: v for k, v in r.items() if k != "community_comments"},
                 "comments": (r.get("community_comments") or [{"count": 0}])[0]["count"]} for r in rows]

    def get_post(self, pid):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", pid or ""):
            return None, []
        rows = self._do("GET", "community_posts", params={"id": f"eq.{pid}", "limit": 1})
        if not rows:
            return None, []
        return rows[0], self._do("GET", "community_comments", params={"post_id": f"eq.{pid}", "order": "created_at.asc", "limit": 200})

    def add_post(self, nick, dev, title, body):
        return self._do("POST", "community_posts", json={"nickname": nick, "device": dev, "title": title, "body": body})[0]

    def add_comment(self, pid, nick, dev, body):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", pid or ""):
            return None
        rows = self._do("POST", "community_comments", json={"post_id": pid, "nickname": nick, "device": dev, "body": body})
        return rows[0] if rows else None

    def del_post(self, pid, dev):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", pid or ""):
            return False
        return bool(self._do("DELETE", "community_posts", params={"id": f"eq.{pid}", "device": f"eq.{dev}"}))

    def del_comment(self, cid, dev):
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", cid or ""):
            return False
        return bool(self._do("DELETE", "community_comments", params={"id": f"eq.{cid}", "device": f"eq.{dev}"}))


_mem = MemoryCommunity()
_sb = SupabaseCommunity(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY) if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY else None
_down_until = 0.0


def backend():
    """Supabase가 되면 Supabase, 오류가 나면 5분간 메모리로 대신한다."""
    return _sb if _sb and time.time() > _down_until else _mem


def use(sb=None, mem=None):
    global _sb, _mem, _down_until
    _sb, _down_until = sb, 0.0
    if mem is not None:
        _mem = mem


def mark_down():
    global _down_until
    _down_until = time.time() + 300
