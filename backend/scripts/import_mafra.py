"""식품안전나라 레시피 JSON을 Supabase에 넣는다.

사용: python3 -m scripts.import_mafra ~/all.json [--dry-run] [--limit N]
      python3 -m scripts.import_mafra --fetch [--dry-run] [--limit N] [--save all.json]
      (--fetch: 파일 없이 식품안전나라 API에서 전체를 1,000개씩 받아 온다. .env나 환경변수의 MAFRA_API_KEY 사용)
- .env의 SUPABASE_URL, SUPABASE_SERVICE_KEY를 읽는다(키는 출력하지 않는다).
- 같은 레시피를 다시 넣어도 중복되지 않는다(source_type + external_id 기준으로 갱신).
- 이미지: data.go.kr/data/15060073 '이용허락범위 제한 없음' 확인(2026-12). 출처 표기와 함께 license에 기록한다.
- 알러지는 재료 이름 키워드로 만든 '추정'이며 verified=false로 저장한다.
"""
IMG_LICENSE="이용허락범위 제한 없음 (data.go.kr 15060073)"
import json, os, pathlib, re, sys
import httpx
from app.adapters.mafra import to_recipe

ALLERGENS = {  # code: (한글명, 재료 키워드)
    "egg": ("난류", r"달걀|계란|메추리알"),
    "milk": ("우유", r"우유|치즈|버터|생크림|요거트|요구르트|크림"),
    "wheat": ("밀", r"밀가루|국수|소면|파스타|빵|부침가루|튀김가루|만두피|우동"),
    "soy": ("대두", r"두부|두유|콩|된장|간장|고추장"),
    "peanut": ("땅콩", r"땅콩"),
    "shellfish": ("갑각류", r"새우|게|꽃게|랍스터"),
    "fish": ("생선", r"멸치|참치|연어|고등어|명태|동태|조기|갈치|다시마육수|멸치육수"),
    "sesame": ("참깨", r"참깨|깨소금|참기름|통깨"),
    "pork": ("돼지고기", r"돼지|삼겹|베이컨|햄"),
    "beef": ("쇠고기", r"쇠고기|소고기|양지"),
    "chicken": ("닭고기", r"닭"),
}


def load_env(path=".env"):
    p = pathlib.Path(path)
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))


def guess_allergens(names: list[str]) -> set[str]:
    text = " ".join(names)
    return {code for code, (_, pat) in ALLERGENS.items() if re.search(pat, text)}


def build_rows(rec):
    """Recipe → 각 테이블에 넣을 행 (recipe_id는 나중에 채운다)."""
    ing = [dict(grp=i.group, name=i.name, amount=i.amount, unit=i.unit, sort_order=n)
           for n, i in enumerate(rec.ingredients)]
    st = [dict(step_no=s.no, body=s.body, timer_seconds=s.timer_seconds) for s in rec.steps]
    img = [dict(step_no=s.no, url=s.image_url, image_type="real_photo", license=IMG_LICENSE, credit="식품의약품안전처 식품안전나라")
           for s in rec.steps if s.image_url]
    if rec.cover_image:
        img.append(dict(step_no=None, url=rec.cover_image, image_type="real_photo", license=IMG_LICENSE, credit="식품의약품안전처 식품안전나라"))
    return ing, st, img


class Supa:
    def __init__(self, url, key, client=None):
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        self.c = client or httpx.Client(timeout=30)

    def _ok(self, r):
        if r.status_code >= 400:     # 키가 들어 있는 헤더는 출력하지 않는다
            raise SystemExit(f"Supabase 오류 {r.status_code}: {r.text[:300]}")
        return r

    def upsert(self, table, rows, conflict, ret=False):
        h = {**self.h, "Prefer": "resolution=merge-duplicates" + (",return=representation" if ret else ",return=minimal")}
        r = self._ok(self.c.post(f"{self.base}/{table}", params={"on_conflict": conflict}, headers=h, json=rows))
        return r.json() if ret else None

    def insert(self, table, rows):
        if rows:
            self._ok(self.c.post(f"{self.base}/{table}", headers={**self.h, "Prefer": "return=minimal"}, json=rows))

    def delete_in(self, table, col, ids):
        self._ok(self.c.delete(f"{self.base}/{table}", headers=self.h, params={col: f"in.({','.join(ids)})"}))

    def select(self, table, params):
        return self._ok(self.c.get(f"{self.base}/{table}", headers=self.h, params=params)).json()


API = "http://openapi.foodsafetykorea.go.kr/api/{key}/COOKRCP01/json/{start}/{end}"


def fetch_all(key, client=None, page=1000, limit=None):
    """식품안전나라 API에서 레시피 원본 행을 전부(또는 limit개) 받아 온다. 키는 출력하지 않는다."""
    from urllib.parse import quote
    c = client or httpx.Client(timeout=60)
    rows, start, total = [], 1, None
    while True:
        end = start + page - 1
        if limit:
            end = min(end, limit)
        r = c.get(API.format(key=quote(key, safe=""), start=start, end=end))
        if r.status_code >= 400:
            raise SystemExit(f"식품안전나라 오류 {r.status_code}")
        body = r.json().get("COOKRCP01") or {}
        code = (body.get("RESULT") or {}).get("CODE")
        if code == "INFO-200":
            break
        if code != "INFO-000":
            raise SystemExit(f"식품안전나라가 요청을 거절했어요: {(body.get('RESULT') or {}).get('MSG', code)} (키를 확인하세요)")
        got = body.get("row") or []
        rows += got
        total = int(body.get("total_count") or 0) or total
        print(f"  받은 레시피 {len(rows)}/{total or '?'}")
        if not got or (total and len(rows) >= total) or (limit and len(rows) >= limit):
            break
        start = end + 1
    return rows


def run(path, supa: Supa | None, limit=None, batch=50):
    rows = path if isinstance(path, list) else json.load(open(path))["COOKRCP01"]["row"]
    recs = [r for r in map(to_recipe, rows) if r and r.ingredients and r.steps]
    if limit:
        recs = recs[:limit]
    stat = dict(read=len(rows), usable=len(recs), ingredients=0, steps=0, images=0, allergy_links=0)
    if supa is None:
        for r in recs:
            i, s, im = build_rows(r)
            stat["ingredients"] += len(i); stat["steps"] += len(s); stat["images"] += len(im)
            stat["allergy_links"] += len(guess_allergens([x.name for x in r.ingredients]))
        return stat
    supa.upsert("allergens", [dict(code=c, label_ko=v[0]) for c, v in ALLERGENS.items()], "code")
    aid = {a["code"]: a["id"] for a in supa.select("allergens", {"select": "id,code"})}
    for b in range(0, len(recs), batch):
        chunk = recs[b:b + batch]
        res = supa.upsert("recipes", [dict(
            title=r.title, description=r.tip, category=r.category, source_type="mafra",
            external_id=r.id) for r in chunk], "source_type,external_id", ret=True)
        rid = {x["external_id"]: x["id"] for x in res}
        ids = list(rid.values())
        for t in ("recipe_ingredients", "recipe_steps", "recipe_images", "recipe_sources", "recipe_allergens"):
            supa.delete_in(t, "recipe_id", ids)
        I, S, M, SRC, AL = [], [], [], [], []
        for r in chunk:
            i, s, im = build_rows(r)
            pid = rid[r.id]
            I += [{**x, "recipe_id": pid} for x in i]
            S += [{**x, "recipe_id": pid} for x in s]
            M += [{**x, "recipe_id": pid} for x in im]
            SRC.append(dict(recipe_id=pid, provider="식품안전나라 COOKRCP01", license=r.license))
            AL += [dict(recipe_id=pid, allergen_id=aid[c], verified=False)
                   for c in guess_allergens([x.name for x in r.ingredients])]
        for t, rs in (("recipe_ingredients", I), ("recipe_steps", S), ("recipe_images", M),
                      ("recipe_sources", SRC), ("recipe_allergens", AL)):
            supa.insert(t, rs)
        stat["ingredients"] += len(I); stat["steps"] += len(S); stat["images"] += len(M); stat["allergy_links"] += len(AL)
        print(f"  {min(b + batch, len(recs))}/{len(recs)} 레시피 완료")
    return stat


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    if limit is not None and str(limit) in args:
        args.remove(str(limit))
    save = sys.argv[sys.argv.index("--save") + 1] if "--save" in sys.argv else None
    if save in args:
        args.remove(save)
    load_env()
    if "--fetch" in sys.argv:
        key = os.getenv("MAFRA_API_KEY", "")
        if not key:
            raise SystemExit(".env 또는 환경변수에 MAFRA_API_KEY를 채워 주세요.")
        path = fetch_all(key, limit=limit)
        if save:
            json.dump({"COOKRCP01": {"row": path}}, open(os.path.expanduser(save), "w"), ensure_ascii=False)
    elif args:
        path = os.path.expanduser(args[0])
    else:
        raise SystemExit("사용: python3 -m scripts.import_mafra ~/all.json | --fetch  [--dry-run] [--limit N]")
    if "--dry-run" in sys.argv:
        print(run(path, None, limit)); sys.exit()
    url, key = os.getenv("SUPABASE_URL", ""), os.getenv("SUPABASE_SERVICE_KEY", "")
    if not url.startswith("https://") or not key:
        raise SystemExit(".env에 SUPABASE_URL, SUPABASE_SERVICE_KEY를 채워 주세요.")
    s = Supa(url, key)
    try:
        s.select("recipes", {"select": "id", "limit": 1})
    except SystemExit as e:
        raise SystemExit(f"{e}\n→ SQL Editor에서 schema.sql을 먼저 실행했는지 확인하세요.")
    print(run(path, s, limit))
