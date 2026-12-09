"""농림축산식품 공공데이터포털 '레시피 기본정보·재료정보·과정정보' 어댑터.

제공: 농림수산식품교육문화정보원 (data.mafra.go.kr). 무료, 트래픽 제한 없음.
확인된 것(2026-12, 포털 명세): 기본정보(Grid_20150827000000000226_1) 필드 RECIPE_ID, RECIPE_NM_KO, SUMRY,
NATION_NM, TY_NM, COOKING_TIME('60분'), CALORIE, QNT('4인분'), LEVEL_NM, IRDNT_CODE, PC_NM.
과정정보(Grid_20150827000000000228_1) 필드 RECIPE_ID, COOKING_NO, COOKING_DC, STEP_TIP.
미확인: 재료정보(Grid_20150827000000000227_1) 필드 — 포털에 명세가 없어 IRDNT_NM / IRDNT_CPCTY / IRDNT_TY_NM으로
가정하고, 다르면 재료 없이(=레시피 제외) 넘어간다. 사진 필드는 없다.
이용허락범위가 포털에 비어 있어 출처만 표시한다. 키는 환경변수 AGRIFOOD_BASIC_KEY / AGRIFOOD_INGREDIENT_KEY / AGRIFOOD_STEP_KEY(없으면 AGRIFOOD_API_KEY)에서만 읽고 URL을 로그에 남기지 않는다.
"""
import asyncio
import re
import time
from urllib.parse import quote, urlencode
import httpx
from .. import config
from ..models import Recipe, Ingredient, Step
from .mafra import VAGUE, VAGUE_DEFAULTS, _clean_amount_text, _num

name = "agrifood"
BASE = "http://211.237.50.150:7080/openapi/{key}/json/{grid}/{start}/{end}"
BASIC, INGR, STEPS = ("Grid_20150827000000000226_1", "Grid_20150827000000000227_1",
                      "Grid_20150827000000000228_1")
LICENSE = "농림수산식품교육문화정보원 레시피 정보 (농림축산식품 공공데이터포털)"
CACHE_SEC = 24 * 3600

_basic: list[dict] = []
_basic_at = 0.0
_lock = asyncio.Lock()
_detail: dict[str, Recipe | None] = {}
last_fields: dict[str, list[str]] = {}     # 진단용: 실제 응답의 필드 이름(값은 담지 않음)


def _timeout() -> float:
    return max(config.EXTERNAL_TIMEOUT, 10)


def _key(grid: str) -> str:
    return {BASIC: config.AGRIFOOD_BASIC_KEY, INGR: config.AGRIFOOD_INGREDIENT_KEY,
            STEPS: config.AGRIFOOD_STEP_KEY}[grid]


def configured() -> bool:
    return bool(config.AGRIFOOD_BASIC_KEY and config.AGRIFOOD_INGREDIENT_KEY and config.AGRIFOOD_STEP_KEY)


async def _rows(client: httpx.AsyncClient, grid: str, start: int, end: int, key_override: str | None = None, **params) -> tuple[list[dict], int]:
    url = BASE.format(key=quote(key_override or _key(grid), safe=""), grid=grid, start=start, end=end)
    if params:
        url += "?" + urlencode(params)
    r = await client.get(url)
    label = {BASIC: '기본정보', INGR: '재료정보', STEPS: '과정정보'}[grid]
    key = key_override or _key(grid)

    def why(msg: str) -> ValueError:                     # 키 값은 절대 싣지 않는다
        return ValueError(f"{label} {msg}".replace(key, "***") if key else f"{label} {msg}")

    try:
        data = r.json()
    except ValueError:
        snippet = re.sub(r"\s+", " ", r.text)[:160]
        hops = " → ".join(f"{h.status_code} {h.url.host}:{h.url.port or 80}{h.url.path} ⇒ {h.headers.get('location', '?')}"
                          for h in r.history) or "이동 없음"
        raise why(f"JSON 아님 (HTTP {r.status_code}, {r.headers.get('content-type', '?')}, "
                  f"최종 {r.url.scheme}://{r.url.host}, 경로 {hops}): {snippet}")
    if not isinstance(data, dict):
        raise why(f"예상 못한 응답 형식 ({type(data).__name__})")
    body = data.get(grid)
    if not isinstance(body, dict):                       # 이름이 다르면 row를 가진 첫 묶음을 쓴다
        body = next((v for v in data.values() if isinstance(v, dict) and ("row" in v or "result" in v)), data)
    lower = {k.lower(): v for k, v in body.items()}
    res = lower.get("result") or {k.lower(): v for k, v in data.items()}.get("result") or {}
    res = {k.lower(): v for k, v in res.items()} if isinstance(res, dict) else {}
    code = res.get("code")
    if code == "INFO-200":
        return [], 0
    if code != "INFO-000":
        raise why(f"요청 거절 ({code}: {res.get('message') or res.get('msg') or ''}) "
                  f"응답 모양={sorted(data)[:5]}/{sorted(body)[:8]}")
    return lower.get("row") or [], int(lower.get("totalcnt") or 0)


async def load_basic(force: bool = False) -> list[dict]:
    """기본정보 전체(수백 건)를 한 번 받아 하루 동안 메모리에 둔다."""
    global _basic, _basic_at
    if _basic and not force and time.time() - _basic_at < CACHE_SEC:
        return _basic
    async with _lock:
        if _basic and not force and time.time() - _basic_at < CACHE_SEC:
            return _basic
        out, start = [], 1
        async with httpx.AsyncClient(timeout=_timeout(), follow_redirects=True) as c:
            while True:
                rows, total = await _rows(c, BASIC, start, start + 999)
                out += rows
                if not rows or len(out) >= total or start > 10000:
                    break
                start += 1000
        _basic, _basic_at = out, time.time()
        return out


def _norm(t: str) -> str:
    return "".join((t or "").split()).lower()


def parse_amount(name_: str, cap: str, group: str) -> Ingredient | None:
    cap = _clean_amount_text((cap or "").strip())
    m = re.match(r"^\s*(\d+\.\d+|\d+\s*/\s*\d+|\d+)\s*~?\s*(?:\d+\s*)?([^\d\s()]{0,6})", cap)
    if m:
        amount = round(_num(m.group(1)), 2)
        if amount > 0:
            return Ingredient(name=name_, amount=amount, unit=(m.group(2) or "개").strip(), group=group)
    key = next((k for k in VAGUE_DEFAULTS if k in name_.replace(" ", "")), None)
    if key and (VAGUE.search(cap) or not cap):
        am, u = VAGUE_DEFAULTS[key]
        return Ingredient(name=name_, amount=am, unit=u, group=group, estimated=True)
    return None


def to_recipe(basic: dict, ingr: list[dict], steps: list[dict]) -> Recipe | None:
    ings = []
    for row in sorted(ingr, key=lambda x: int(x.get("IRDNT_SN") or 0)):
        nm = (row.get("IRDNT_NM") or "").strip()
        if nm and (i := parse_amount(nm, row.get("IRDNT_CPCTY") or "", (row.get("IRDNT_TY_NM") or "재료").strip())):
            ings.append(i)
    st = []
    for row in sorted(steps, key=lambda x: int(x.get("COOKING_NO") or 0)):
        body = re.sub(r"\s+", " ", (row.get("COOKING_DC") or "")).strip()
        if not body:
            continue
        tip = (row.get("STEP_TIP") or "").strip()
        if tip:
            body += f" (팁: {tip})"
        m = re.search(r"(\d+)\s*분", body)
        st.append(Step(no=len(st) + 1, body=body, timer_seconds=int(m.group(1)) * 60 if m and int(m.group(1)) else None))
    if not ings or not st:
        return None
    mins = re.search(r"\d+", basic.get("COOKING_TIME") or "")
    serv = re.search(r"\d+", basic.get("QNT") or "")
    return Recipe(id=f"af_{basic['RECIPE_ID']}", title=basic["RECIPE_NM_KO"].strip(), source_type="agrifood",
                  cook_minutes=int(mins.group()) if mins else None, servings=int(serv.group()) if serv else None,
                  category=(basic.get("TY_NM") or None), tip=(basic.get("SUMRY") or "").strip() or None,
                  ingredients=ings, steps=st, license=LICENSE, allergens_verified=False)


async def detail(basic: dict) -> Recipe | None:
    rid = str(basic["RECIPE_ID"])
    if rid not in _detail:
        async with httpx.AsyncClient(timeout=_timeout(), follow_redirects=True) as c:
            (ingr, _), (steps, _) = await asyncio.gather(_rows(c, INGR, 1, 100, RECIPE_ID=rid),
                                                         _rows(c, STEPS, 1, 100, RECIPE_ID=rid))
        if ingr:
            last_fields["ingredients"] = sorted(ingr[0])
        if steps:
            last_fields["steps"] = sorted(steps[0])
        _detail[rid] = to_recipe(basic, ingr, steps)
    return _detail[rid]


def match(rows: list[dict], query: str, limit: int) -> list[dict]:
    q = _norm(query)
    if not q:
        return []
    hits = [r for r in rows if q in _norm(r.get("RECIPE_NM_KO", ""))]
    hits.sort(key=lambda r: (_norm(r["RECIPE_NM_KO"]) != q, len(r["RECIPE_NM_KO"])))
    return hits[:limit]


async def search(query: str, limit: int = 10) -> list[Recipe]:
    if not configured():
        return []
    hits = match(await load_basic(), query, limit)
    out = await asyncio.gather(*(detail(b) for b in hits), return_exceptions=True)
    return [r for r in out if isinstance(r, Recipe)]


async def probe_sample() -> str:
    """포털 공개 시험 키(sample)로 기본정보 1건을 요청해 주소 형식이 맞는지 본다(진단용)."""
    try:
        async with httpx.AsyncClient(timeout=_timeout(), follow_redirects=True) as c:
            rows, total = await _rows(c, BASIC, 1, 1, key_override="sample")
        return f"sample 키 성공 (전체 {total}건, 첫 메뉴 {rows[0].get('RECIPE_NM_KO') if rows else '-'})"
    except Exception as e:
        return f"sample 키도 실패: {e}" if isinstance(e, ValueError) else f"sample 키도 실패: {type(e).__name__}"
