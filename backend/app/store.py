"""자체 DB 자리표시자. 실제로는 Supabase(recipes 계열 테이블) 조회로 교체한다.
data/recipes.json(앱의 레시피 데이터)을 읽을 수 있으면 읽는다."""
import json, pathlib
from .models import Recipe

_DATA: dict[str, Recipe] = {}


def load(items: list[Recipe]):
    _DATA.clear()
    _DATA.update({r.id: r for r in items})


def get(rid: str | None) -> Recipe | None:
    return _DATA.get(rid) if rid else None


def search_own(q: str, limit: int = 10) -> list[Recipe]:
    q = q.strip().lower()
    return [r for r in _DATA.values() if q in r.title.lower()][:limit]
