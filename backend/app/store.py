"""자체 DB 접근. SUPABASE_URL/SERVICE_KEY가 있으면 Supabase(PostgREST)를, 없으면 메모리를 쓴다.
라이선스가 확인되지 않은 이미지(license is null)는 API 응답에 싣지 않는다."""
import re
from collections import Counter
import httpx
from . import config
from .adapters.mafra import matches_step_photo
from .models import Recipe, Ingredient, Step

_UUID = re.compile(r"^[0-9a-fA-F-]{36}$")
_UNSAFE = re.compile(r"[*,()%\\]")


class MemoryStore:
    def __init__(self, items: list[Recipe] | None = None):
        self.data = {r.id: r for r in (items or [])}

    def get(self, rid):
        return self.data.get(rid) if rid else None

    def search(self, q, limit=10):
        q = q.strip().lower()
        return [r for r in self.data.values() if q in r.title.lower()][:limit]

    def photo_for(self, title):
        return _pick_photo(title, [(r.id, r.title, r.cover_image) for r in self.data.values() if r.cover_image])

    def search_any(self, kws, limit=10):
        ks = [k for k in kws if k]
        return [r for r in self.data.values() if any(k in r.title for k in ks)][:limit]

    def by_ingredients(self, items, exclude_allergens=(), limit=10):
        items = _clean_items(items)
        cands = [dict(id=r.id, title=r.title, category=r.category, ings=[i.name for i in r.ingredients])
                 for r in self.data.values() if not (set(exclude_allergens) & set(r.allergens))]
        return focus_rank(items, cands, limit)


def _clean_items(items):
    return [x for x in (re.sub(r"[%_\\*,()]", "", i).strip() for i in items) if x][:10]


# --- 재료 중심 추천 -------------------------------------------------------------------------
# '두부 있어'라고 했을 때 두부가 고명으로만 들어간 레시피가 아니라, 두부가 중심인 레시피를 먼저 보여 준다.
# 기준: ① 이름에 재료가 들어간 레시피 ② 입력한 재료가 레시피의 주재료(앞쪽 재료·핵심 재료 비중)인 레시피.
# 기본 양념(소금·간장·설탕 등)은 '부재료'로 세지 않는다.
_PANTRY = re.compile(
    r"^(물|소금|맛소금|후추|후춧가루|설탕|식용유|올리브유|올리브오일|카놀라유|포도씨유|참기름|들기름|깨|통깨|참깨|깨소금|"
    r"간장|국간장|진간장|양조간장|맛술|미림|청주|식초|다진\s?마늘|마늘|대파|쪽파|파|생강|생강즙|고춧가루|고추장|된장|"
    r"전분|녹말가루|감자전분|부침가루|튀김가루|굴소스|물엿|올리고당|꿀|육수|다시마|멸치|맛간장|참치액|액젓|새우젓|"
    r"고추기름|케첩|마요네즈|머스터드|버터|우유)$"
)
_ALIAS = {"계란": ["달걀"], "달걀": ["계란"], "돼지": ["돼지고기"], "소고기": ["쇠고기"], "쇠고기": ["소고기"],
          "닭": ["닭고기"], "닭고기": ["닭"], "김치": ["배추김치", "묵은지"]}
_KEEP_RATIO = 0.34      # 핵심(부재료 제외) 재료 중 입력한 재료가 차지하는 최소 비율


def _norm(t: str) -> str:
    return re.sub(r"\s+", "", t or "")


def _hit(item: str, text: str) -> bool:
    item, text = _norm(item), _norm(text)
    return bool(item) and (item in text or any(a in text for a in _ALIAS.get(item, [])))


def focus_rank(items, cands, limit=10):
    """cands: [{id,title,category,ings:[재료 이름(조리 순서대로)]}] → 재료가 중심인 레시피만, 좋은 순서로."""
    items = [i for i in items if _norm(i)]
    out = []
    for c in cands:
        names = [n for n in c.get("ings", []) if n]
        core = [n for n in names if not _PANTRY.match(n.strip())]
        matched = [it for it in items if any(_hit(it, n) for n in names)]
        title_hits = [it for it in items if _hit(it, c["title"])]
        if not (matched or title_hits):
            continue
        core_hit = [n for n in core if any(_hit(it, n) for it in items)]
        share = len(core_hit) / max(len(core), 1)
        lead = core[:3]                                    # 맨 앞 핵심 재료 3개 = 주재료 후보
        is_main = any(_hit(it, n) for n in lead for it in items)
        if not (title_hits or (is_main and share >= _KEEP_RATIO)):
            continue                                       # 재료가 부재료로만 들어간 레시피는 뺀다
        extras = [n for n in core if n not in core_hit]
        out.append(dict(id=c["id"], title=c["title"], category=c.get("category"),
                        matched=len(set(matched) | set(title_hits)), total=len(names),
                        matched_names=sorted(set(core_hit)), focus=round(share, 2),
                        title_hit=bool(title_hits), extras=extras[:6]))
    out.sort(key=lambda d: (-int(d["title_hit"]), -d["matched"], -d["focus"], len(d["extras"]), d["title"]))
    return out[:limit]


class SupabaseStore:
    def __init__(self, url, key, client=None):
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": key, "Authorization": f"Bearer {key}"}
        self.c = client or httpx.Client(timeout=10)

    def _get(self, table, params):
        r = self.c.get(f"{self.base}/{table}", headers=self.h, params=params)
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:200]}")
        return r.json()

    def search(self, q, limit=10):
        q = _UNSAFE.sub(" ", q).strip()
        if not q:
            return []
        rows = self._get("recipes", {"select": "id,title,source_type,category,description",
                                     "title": f"ilike.*{q}*", "limit": limit, "order": "title"})
        return [Recipe(id=r["id"], title=r["title"], source_type=r["source_type"],
                       category=r.get("category"), tip=r.get("description")) for r in rows]

    def search_any(self, kws, limit=10):
        ks = [_UNSAFE.sub("", k).strip() for k in kws]
        ks = [k for k in ks if k][:12]
        if not ks:
            return []
        rows = self._get("recipes", {"select": "id,title,source_type,category,description", "limit": limit,
                                     "or": "(" + ",".join(f"title.ilike.*{k}*" for k in ks) + ")"})
        return [Recipe(id=r["id"], title=r["title"], source_type=r["source_type"],
                       category=r.get("category"), tip=r.get("description")) for r in rows]

    def by_ingredients(self, items, exclude_allergens=(), limit=10):
        items = _clean_items(items)
        if not items:
            return []
        r = self.c.post(f"{self.base}/rpc/recipes_by_ingredients", headers=self.h,
                        json={"items": items, "exclude_allergens": list(exclude_allergens), "max_results": 50})
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:200]}")
        base = r.json()
        try:
            return self._focus(items, base, limit)
        except Exception:                       # 재료 목록을 못 가져와도 기존 순서로 답한다
            return base[:limit]

    def _focus(self, items, base, limit):
        cands = {d["id"]: dict(id=d["id"], title=d["title"], category=d.get("category"), ings=[]) for d in base}
        for it in items[:5]:                    # 이름에 재료가 들어간 레시피는 RPC 상위 50개 밖에 있어도 후보에 넣는다
            for row in self._get("recipes", {"select": "id,title,category", "title": f"ilike.*{it}*", "limit": 30}):
                cands.setdefault(row["id"], dict(id=row["id"], title=row["title"], category=row.get("category"), ings=[]))
        if not cands:
            return []
        ids = ",".join(cands)
        rows = self._get("recipe_ingredients", {"select": "recipe_id,name,sort_order", "recipe_id": f"in.({ids})",
                                                "order": "sort_order.asc", "limit": 3000})
        for row in rows:
            if row["recipe_id"] in cands:
                cands[row["recipe_id"]]["ings"].append(row["name"])
        return focus_rank(items, list(cands.values()), limit)

    def photo_for(self, title):
        q = _UNSAFE.sub(" ", title).strip()
        if len(q) < 2:
            return None
        rows = self._get("recipes", {"select": "id,title,recipe_images(url,step_no,license)",
                                     "title": f"ilike.*{q}*", "limit": 20})
        cands = []
        for r in rows:
            ok = [i for i in r.get("recipe_images", []) if i.get("license")]
            cover = next((i["url"] for i in ok if i.get("step_no") is None), None)
            if not cover and ok:
                cover = sorted(ok, key=lambda i: i.get("step_no") or 0)[-1]["url"]
            if cover:
                cands.append((r["id"], r["title"], cover))
        return _pick_photo(title, cands)

    def get(self, rid):
        if not rid or not _UUID.match(rid):
            return None
        rows = self._get("recipes", {
            "id": f"eq.{rid}", "limit": 1,
            "select": "*,recipe_ingredients(*),recipe_steps(*),recipe_images(*),"
                      "recipe_allergens(verified,allergens(code))"})
        return _to_recipe(rows[0]) if rows else None


def _to_recipe(r: dict) -> Recipe:
    ok = [i for i in r.get("recipe_images", []) if i.get("license")]  # 이용허락 확인분만
    imgs = {i["step_no"]: i for i in ok if i.get("step_no") is not None}
    cover = next((i["url"] for i in ok if i.get("step_no") is None), None)
    image_counts = Counter(i["url"] for i in imgs.values())
    steps = []
    for s in sorted(r.get("recipe_steps", []), key=lambda x: x["step_no"]):
        im = imgs.get(s["step_no"])
        if im and (im["url"] == cover or image_counts[im["url"]] > 1 or (
                r["source_type"] == "mafra"
                and not matches_step_photo(im["url"], r.get("external_id"), s["step_no"]))):
            im = None
        steps.append(Step(no=s["step_no"], body=s["body"], timer_seconds=s.get("timer_seconds"),
                          image_url=im["url"] if im else None, image_type=im["image_type"] if im else None))
    ings = [Ingredient(name=i["name"], amount=float(i["amount"]), unit=i["unit"], group=i.get("grp") or "재료")
            for i in sorted(r.get("recipe_ingredients", []), key=lambda x: x.get("sort_order", 0))]
    al = r.get("recipe_allergens", [])
    if not cover:  # 대표 사진이 없으면 마지막(완성) 단계 사진 → 첫 단계 사진 순으로 대신 쓴다
        withimg = [s for s in steps if s.image_url]
        cover = (withimg[-1].image_url if withimg else None)
    return Recipe(id=r["id"], title=r["title"], source_type=r["source_type"], category=r.get("category"),
                  cook_minutes=r.get("cook_minutes"), servings=r.get("servings"), tip=r.get("description"),
                  ingredients=ings, steps=steps, cover_image=cover,
                  allergens=sorted({a["allergens"]["code"] for a in al if a.get("allergens")}),
                  allergens_verified=bool(al) and all(a.get("verified") for a in al))


_backend = (SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
            if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY else MemoryStore())


def use(backend):
    global _backend
    _backend = backend


def load(items: list[Recipe]):          # 테스트·로컬용: 메모리 저장소로 전환
    use(MemoryStore(items))


def get(rid):
    return _backend.get(rid)


def _pick_photo(title, cands):
    """제목이 같으면 exact, 한쪽이 다른 쪽을 포함하면(가장 짧은 제목) 비슷한 요리 사진으로 돌려준다."""
    key = "".join(title.split())
    best = None
    for rid, t, url in cands:
        tk = "".join(t.split())
        if tk == key:
            return {"id": rid, "title": t, "url": url, "exact": True}
        if key and (key in tk or tk in key) and (best is None or len(tk) < len(best[1])):
            best = (rid, tk, url, t)
    return {"id": best[0], "title": best[3], "url": best[2], "exact": False} if best else None


def photo_for(title):
    return _backend.photo_for(title)


def by_ingredients(items, exclude_allergens=(), limit=10):
    return _backend.by_ingredients(items, exclude_allergens, limit)


def search_own(q, limit=10):
    return _backend.search(q, limit)


def search_any(kws, limit=10):
    return _backend.search_any(kws, limit)
