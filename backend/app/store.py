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

    def search_any(self, kws, limit=10):
        ks = [k for k in kws if k]
        return [r for r in self.data.values() if any(k in r.title for k in ks)][:limit]

    def find_ai(self, key):
        return self.data.get(f"ai_{key}")

    def save_ai(self, key, recipe: Recipe):
        rec = recipe.model_copy(update={"id": f"ai_{key}", "ai_generated": True})
        self.data[rec.id] = rec
        return rec

    def by_ingredients(self, items, exclude_allergens=(), limit=10):
        items = _clean_items(items)
        out = []
        for r in self.data.values():
            if set(exclude_allergens) & set(r.allergens):
                continue
            hit = {it: [i.name for i in r.ingredients if it in i.name] for it in items}
            matched = [it for it, v in hit.items() if v]
            if matched:
                out.append(dict(id=r.id, title=r.title, category=r.category, matched=len(matched),
                                total=len(r.ingredients),
                                matched_names=sorted({n for v in hit.values() for n in v})))
        out.sort(key=lambda d: (-d["matched"], -d["matched"] / max(d["total"], 1), d["title"]))
        return out[:limit]


def _clean_items(items):
    return [x for x in (re.sub(r"[%_\\*,()]", "", i).strip() for i in items) if x][:10]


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
        rows = self._get("recipes", {"select": "id,title,source_type,category,description,external_id",
                                     "title": f"ilike.*{q}*", "limit": limit, "order": "title"})
        return [Recipe(id=r["id"], title=r["title"], source_type=r["source_type"], category=r.get("category"),
                       tip=r.get("description"), ai_generated=_is_ai(r)) for r in rows]

    def search_any(self, kws, limit=10):
        ks = [_UNSAFE.sub("", k).strip() for k in kws]
        ks = [k for k in ks if k][:12]
        if not ks:
            return []
        rows = self._get("recipes", {"select": "id,title,source_type,category,description,external_id", "limit": limit,
                                     "or": "(" + ",".join(f"title.ilike.*{k}*" for k in ks) + ")"})
        return [Recipe(id=r["id"], title=r["title"], source_type=r["source_type"], category=r.get("category"),
                       tip=r.get("description"), ai_generated=_is_ai(r)) for r in rows]

    def by_ingredients(self, items, exclude_allergens=(), limit=10):
        items = _clean_items(items)
        if not items:
            return []
        r = self.c.post(f"{self.base}/rpc/recipes_by_ingredients", headers=self.h,
                        json={"items": items, "exclude_allergens": list(exclude_allergens), "max_results": limit})
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:200]}")
        return r.json()

    def find_ai(self, key):
        rows = self._get("recipes", {"source_type": "eq.own", "external_id": f"eq.ai:{key}", "select": "id", "limit": 1})
        return self.get(rows[0]["id"]) if rows else None

    def _post(self, table, rows, prefer="return=minimal", params=None):
        r = self.c.post(f"{self.base}/{table}", params=params or {},
                        headers={**self.h, "Content-Type": "application/json", "Prefer": prefer}, json=rows)
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:200]}")
        return r

    def save_ai(self, key, recipe: Recipe):
        """AI가 만든 레시피를 저장한다. 같은 메뉴(key)는 한 번만 저장된다."""
        from .services.allergy import ALLERGENS, guess_allergens
        res = self._post("recipes", [dict(
            title=recipe.title, description=recipe.tip, category=recipe.category, source_type="own",
            external_id=f"ai:{key}", cook_minutes=recipe.cook_minutes, servings=recipe.servings)],
            prefer="resolution=ignore-duplicates,return=representation",
            params={"on_conflict": "source_type,external_id"}).json()
        if not res:                      # 이미 누가 저장했다
            return self.find_ai(key)
        rid = res[0]["id"]
        self._post("recipe_ingredients", [dict(recipe_id=rid, grp=i.group, name=i.name, amount=i.amount, unit=i.unit,
                                               sort_order=n) for n, i in enumerate(recipe.ingredients)])
        self._post("recipe_steps", [dict(recipe_id=rid, step_no=s.no, body=s.body, timer_seconds=s.timer_seconds)
                                    for s in recipe.steps])
        self._post("recipe_sources", [dict(recipe_id=rid, provider="AI 생성(모아쿡, 검증 전)", license=None)])
        codes = guess_allergens([i.name for i in recipe.ingredients])
        if codes:
            aid = {a["code"]: a["id"] for a in self._get("allergens", {"select": "id,code"})}
            self._post("recipe_allergens", [dict(recipe_id=rid, allergen_id=aid[c], verified=False)
                                            for c in codes if c in aid])
        return self.get(rid)

    def get(self, rid):
        if not rid or not _UUID.match(rid):
            return None
        rows = self._get("recipes", {
            "id": f"eq.{rid}", "limit": 1,
            "select": "*,recipe_ingredients(*),recipe_steps(*),recipe_images(*),"
                      "recipe_allergens(verified,allergens(code))"})
        return _to_recipe(rows[0]) if rows else None


def _is_ai(r: dict) -> bool:
    return r.get("source_type") == "own" and str(r.get("external_id") or "").startswith("ai:")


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
                  allergens_verified=bool(al) and all(a.get("verified") for a in al), ai_generated=_is_ai(r))


_backend = (SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
            if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY else MemoryStore())


def use(backend):
    global _backend
    _backend = backend


def load(items: list[Recipe]):          # 테스트·로컬용: 메모리 저장소로 전환
    use(MemoryStore(items))


def get(rid):
    return _backend.get(rid)


def by_ingredients(items, exclude_allergens=(), limit=10):
    return _backend.by_ingredients(items, exclude_allergens, limit)


def search_own(q, limit=10):
    return _backend.search(q, limit)


def search_any(kws, limit=10):
    return _backend.search_any(kws, limit)


def find_ai(key):
    return _backend.find_ai(key)


def save_ai(key, recipe: Recipe):
    return _backend.save_ai(key, recipe)
