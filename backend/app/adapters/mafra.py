"""식품안전나라 '조리식품의 레시피 DB'(COOKRCP01) 어댑터.

확인된 것: 실제 응답(2026-12-02, 사용자 터미널 캡처)에서 아래 필드가 보였다.
RCP_SEQ, RCP_NM, RCP_WAY2(조리방법), RCP_PAT2(요리종류), RCP_PARTS_DTLS(재료 문장),
MANUAL01~20(단계), MANUAL_IMG01~20(단계 이미지), ATT_FILE_NO_MAIN/MK(대표 이미지),
INFO_WGT/ENG/CAR/PRO/FAT/NA(영양), HASH_TAG, RCP_NA_TIP.
미확인: 오류 응답 형식, 호출 한도, 이미지 이용 조건(라이선스) — 이미지는 확인 전까지 앱에서 숨긴다.
키는 환경변수에서만 읽고 로그에 URL을 남기지 않는다(키가 경로에 들어 있음).
"""
import re
from urllib.parse import quote, urlsplit
import httpx
from .. import config
from ..models import Recipe, Ingredient, Step

name = "mafra"
BASE = "http://openapi.foodsafetykorea.go.kr/api/{key}/COOKRCP01/json/1/{n}/RCP_NM={q}"
LICENSE = "식품의약품안전처 공공데이터 · 이용허락범위 제한 없음 (data.go.kr 15060073)"

UNITS = r"(kg|g|ml|L|l|컵|큰술|작은술|T|t|개|마리|줄기|쪽|장|봉지|모|캔|㎖|㎏|Ts|ts|cm|㎝|알|뿌리|포기|단|송이|조각|토막|꼬집|방울|잔|스푼|스쿱|줌|판|통|봉|팩)"
NUM = r"(\d+\.\d+|\d+\s*/\s*\d+|\d+)"
VULGAR = {"½": 0.5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 0.25, "¾": 0.75, "⅛": 0.125}
# '약간' 같은 표현을 규칙 5-7에 맞춰 숫자로 바꾸는 기준표 (estimated=True로 표시)
VAGUE_DEFAULTS = {"소금": (0.5, "작은술"), "후추": (0.3, "작은술"), "설탕": (1, "작은술"),
                  "식용유": (1, "큰술"), "참기름": (1, "작은술"), "깨": (1, "작은술"),
                  "물": (50, "ml"), "간장": (1, "작은술"), "식초": (1, "작은술"),
                  "청주": (1, "큰술"), "맛술": (1, "큰술"), "고춧가루": (1, "작은술"), "다진마늘": (0.5, "작은술"),
                  "버터": (5, "g"), "올리브유": (1, "큰술"), "들기름": (1, "작은술"), "마요네즈": (1, "큰술")}
VAGUE = re.compile(r"약간|조금|적당량|적당히|소량|취향")


def _num(t: str) -> float:
    t = t.replace(" ", "")
    if "/" in t:
        a, b = t.split("/")
        return int(a) / int(b)
    return float(t)


def _clean_amount_text(t: str) -> str:
    for k, v in VULGAR.items():
        t = re.sub(r"(\d)" + k, lambda m: str(int(m.group(1)) + v), t)
        t = t.replace(k, str(v))
    return t


def _protect(line: str) -> str:
    return re.sub(r"\([^)]*\)", lambda m: m.group(0).replace(",", "·"), line)


def parse_ingredients(text: str) -> list[Ingredient]:
    """재료 문장 → Ingredient 목록. 확인된 형식 두 가지:
    ① '재료 닭가슴살(60g), 애호박(30g)\n김치(120g)'
    ② '●주재료 : 배추 70g(1/10개), 소금 5g(1/2작은술)\n●양념 : 무 10g(3cm)'  (소제목은 group으로 저장)"""
    text = re.sub(r"^\s*(재료|주재료)\s*(?=[^:：])", "", text or "")
    out: list[Ingredient] = []
    group0 = "재료"
    for li, line in enumerate(re.split(r"\n", text)):
        line = line.strip()
        if not line:
            continue
        group = group0
        hm = re.match(r"^[●•·\-]?\s*([^:：●,()]{1,12}?)\s*[:：]\s*(.*)$", line)
        if hm:
            group, line = hm.group(1).strip(), hm.group(2)
            group0 = group
        elif not re.search(r"\d", line) and not VAGUE.search(line) and "," not in line:
            if line.startswith(("●", "•")) or li > 0:      # 소제목만 있는 줄
                group0 = line.lstrip("●• ").strip()
            continue                                         # 첫 줄 제목은 무시
        elif line.startswith(("●", "•")):
            m2 = re.match(r"^[●•]\s*(\S+)\s+(.*)$", line)
            if m2 and not re.search(r"\d", m2.group(1)):
                group0 = group = m2.group(1)
                line = m2.group(2)
        line = _protect(line)
        for it in (x.strip() for x in line.split(",")):
            if not it:
                continue
            it = _clean_amount_text(it)
            m = re.match(rf"^(?P<n>[^\d]+?)\s*[\(\s·]?\s*{NUM}\s*{UNITS}(?![가-힣A-Za-z])", it)
            if not m:
                m = re.match(rf"^(?P<n>.+?)\s*[\(\s·]\s*{NUM}\s*{UNITS}(?![가-힣A-Za-z])", it)
            if m:
                nm = re.sub(r"\s+", " ", m.group("n")).strip(" (·")
                nm = re.sub(r"\(([^)·]*)·?$", r"(\1)", nm)      # '닭고기(가슴살' → '닭고기(가슴살)'
                out.append(Ingredient(name=nm, amount=round(_num(m.group(2)), 2),
                                      unit=m.group(3), group=group))
                continue
            base = VAGUE.sub("", it).strip(" ()")
            if VAGUE.search(it):
                key = next((k for k in VAGUE_DEFAULTS if k in base.replace(" ", "")), None)
                if key:
                    am, u = VAGUE_DEFAULTS[key]
                    out.append(Ingredient(name=base, amount=am, unit=u, group=group, estimated=True))
    return out


def matches_step_photo(url: str, recipe_id: str | None, step_no: int) -> bool:
    """Use catalog naming only for recognized Food Safety Korea image URLs."""
    path = urlsplit(url)
    if path.hostname not in {"foodsafetykorea.go.kr", "www.foodsafetykorea.go.kr"}:
        return True
    if re.search(r"/10_\d+_\d+\.", path.path, re.I):
        return False
    match = re.search(r"/20_(\d+)_(\d+)\.", path.path, re.I)
    if not match:
        return True
    source_id = str(recipe_id or "")
    return ((not source_id.isdecimal() or int(match[1]) == int(source_id))
            and int(match[2]) == step_no)


def parse_steps(raw: dict) -> list[Step]:
    steps = []
    for i in range(1, 21):
        body = (raw.get(f"MANUAL{i:02d}") or "").strip()
        if not body:
            continue
        body = re.sub(r"^\d+\s*\.\s*", "", body)
        body = re.sub(r"[a-z]$", "", body).strip()          # 끝에 붙는 이미지 표시 글자 제거
        sec = None
        m = re.search(r"(\d+)\s*분", body)
        if m:
            sec = int(m.group(1)) * 60
        img = (raw.get(f"MANUAL_IMG{i:02d}") or "").strip() or None
        if img and not matches_step_photo(img, raw.get("RCP_SEQ"), i):
            img = None
        steps.append(Step(no=len(steps) + 1, body=body, timer_seconds=sec,
                          image_url=img, image_type="real_photo" if img else None))
    return steps


def to_recipe(raw: dict) -> Recipe | None:
    try:
        steps = parse_steps(raw)
        cover = next((value.strip() for field in ("ATT_FILE_NO_MAIN", "ATT_FILE_NO_MK")
                      if (value := raw.get(field)) and value.strip()), None)
        return Recipe(
            id=str(raw["RCP_SEQ"]), title=raw["RCP_NM"].strip(), source_type="mafra",
            category=raw.get("RCP_PAT2") or None, method=raw.get("RCP_WAY2") or None,
            tip=(raw.get("RCP_NA_TIP") or "").strip() or None,
            cover_image=cover or next((step.image_url for step in reversed(steps) if step.image_url), None),
            ingredients=parse_ingredients(raw.get("RCP_PARTS_DTLS", "")),
            steps=steps, license=LICENSE,
            allergens_verified=False,       # 이 API에는 알러지 정보가 없다 → '확인 필요'
        )
    except KeyError:
        return None


async def fetch_rows(query: str | None, limit: int) -> list[dict]:
    url = BASE.format(key=quote(config.MAFRA_API_KEY, safe=""), n=limit, q=quote(query or "", safe=""))
    if query is None:
        url = url.rsplit("/", 1)[0]
    async with httpx.AsyncClient(timeout=config.EXTERNAL_TIMEOUT) as client:
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()
    body = payload.get("COOKRCP01") or {}
    code = (body.get("RESULT") or payload.get("RESULT") or {}).get("CODE")
    if code == "INFO-200":
        return []
    if code != "INFO-000":
        raise ValueError("Food Safety Korea rejected the request")
    return body.get("row") or []


async def search(query: str, limit: int = 10) -> list[Recipe]:
    if not config.MAFRA_API_KEY:
        return []
    return [recipe for row in await fetch_rows(query, limit) if (recipe := to_recipe(row))][:limit]
