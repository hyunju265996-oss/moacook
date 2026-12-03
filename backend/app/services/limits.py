"""간단한 메모리 사용량 제한(서버 1대 기준). IP별 분/일 한도 + 전체 하루 LLM 호출 상한."""
import time
from collections import defaultdict, deque
from .. import config

_min: dict[str, deque] = defaultdict(deque)
_day: dict[str, list] = {}
_llm = {"day": "", "n": 0}


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime())


def allow(ip: str, now: float | None = None) -> bool:
    now = now or time.time()
    q = _min[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= config.RATE_PER_MIN:
        return False
    d = _today()
    rec = _day.get(ip)
    if not rec or rec[0] != d:
        rec = _day[ip] = [d, 0]
    if rec[1] >= config.RATE_PER_DAY:
        return False
    q.append(now)
    rec[1] += 1
    if len(_day) > 5000:
        _day.clear()
    return True


def llm_budget() -> bool:
    d = _today()
    if _llm["day"] != d:
        _llm.update(day=d, n=0)
    if _llm["n"] >= config.LLM_DAILY_CAP:
        return False
    _llm["n"] += 1
    return True


def reset():
    _min.clear(); _day.clear(); _k.clear(); _llm.update(day="", n=0)


_k: dict[str, deque] = defaultdict(deque)


def allow_key(key: str, per_min: int, now: float | None = None) -> bool:
    """글쓰기처럼 따로 제한할 때 쓰는 분당 한도."""
    now = now or time.time()
    q = _k[key]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= per_min:
        return False
    q.append(now)
    if len(_k) > 5000:
        _k.clear()
    return True
