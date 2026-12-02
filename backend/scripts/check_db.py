"""실제 Supabase에 연결해 검색·상세 조회가 되는지 확인한다. 사용: python3 -m scripts.check_db 김치"""
import sys
from app import store, config

if not (config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY):
    raise SystemExit(".env에 SUPABASE_URL, SUPABASE_SERVICE_KEY가 필요해요.")
q = sys.argv[1] if len(sys.argv) > 1 else "김치"
found = store.search_own(q, 5)
print(f"'{q}' 검색 {len(found)}개:", [r.title for r in found])
if found:
    r = store.get(found[0].id)
    print("상세:", r.title, "| 재료", len(r.ingredients), "| 단계", len(r.steps),
          "| 알러지 추정", r.allergens, "| 알러지 검증", r.allergens_verified)
    print("첫 재료:", [(i.name, i.amount, i.unit) for i in r.ingredients[:3]])
    print("이미지가 있는 단계(라이선스 확인분만):", sum(1 for s in r.steps if s.image_url))

if len(sys.argv) > 2:      # 예: python3 -m scripts.check_db 김치 두부,달걀
    items = sys.argv[2].split(",")
    try:
        res = store.by_ingredients(items, [], 5)
    except RuntimeError as e:
        raise SystemExit(f"재료 검색 실패: {e}\n→ SQL Editor에서 ingredient_search.sql을 실행했는지 확인하세요.")
    print(f"재료 {items} 검색:")
    for d in res:
        print(f"  {d['title']} — {d['matched']}/{len(items)}개 일치, 레시피 재료 {d['total']}개")
