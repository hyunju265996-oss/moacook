import asyncio
import httpx
import pytest
from app import config
from app.adapters import agrifood, korean

BASIC = [{"RECIPE_ID": 1, "RECIPE_NM_KO": "나물비빔밥", "SUMRY": "영양만점", "TY_NM": "밥", "COOKING_TIME": "60분", "QNT": "4인분"},
         {"RECIPE_ID": 7, "RECIPE_NM_KO": "김치찌개", "SUMRY": "", "TY_NM": "찌개/전골/스튜", "COOKING_TIME": "30분", "QNT": "2인분"},
         {"RECIPE_ID": 8, "RECIPE_NM_KO": "참치김치찌개", "TY_NM": "찌개", "COOKING_TIME": "25분", "QNT": "2인분"}]
INGR = [{"RECIPE_ID": 7, "IRDNT_SN": 1, "IRDNT_NM": "김치", "IRDNT_CPCTY": "200g", "IRDNT_TY_NM": "주재료"},
        {"RECIPE_ID": 7, "IRDNT_SN": 2, "IRDNT_NM": "두부", "IRDNT_CPCTY": "1/2모", "IRDNT_TY_NM": "부재료"},
        {"RECIPE_ID": 7, "IRDNT_SN": 3, "IRDNT_NM": "소금", "IRDNT_CPCTY": "약간", "IRDNT_TY_NM": "양념"},
        {"RECIPE_ID": 7, "IRDNT_SN": 4, "IRDNT_NM": "고명", "IRDNT_CPCTY": "", "IRDNT_TY_NM": "양념"}]
STEPS = [{"RECIPE_ID": 7, "COOKING_NO": 2, "COOKING_DC": "물을 붓고 15분 끓인다.", "STEP_TIP": ""},
         {"RECIPE_ID": 7, "COOKING_NO": 1, "COOKING_DC": "김치를 볶는다.", "STEP_TIP": "참기름을 쓰면 고소해요"}]


def handler(req: httpx.Request):
    key, grid = req.url.path.split("/")[2], req.url.path.split("/")[4]
    assert key == {agrifood.BASIC: "KB", agrifood.INGR: "KI", agrifood.STEPS: "KS"}[grid]   # API마다 자기 키
    data = {agrifood.BASIC: BASIC, agrifood.INGR: INGR, agrifood.STEPS: STEPS}[grid]
    return httpx.Response(200, json={grid: {"totalCnt": len(data), "result": {"code": "INFO-000"}, "row": data}})


@pytest.fixture
def api(monkeypatch):
    for k, v in (("BASIC", "KB"), ("INGREDIENT", "KI"), ("STEP", "KS")):
        monkeypatch.setattr(config, f"AGRIFOOD_{k}_KEY", v)
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler)))
    agrifood._basic.clear(); agrifood._detail.clear()
    yield


def test_search_exact_first_and_parsed(api):
    rs = asyncio.run(agrifood.search("김치 찌개", 5))
    assert [r.title for r in rs] == ["김치찌개", "참치김치찌개"]
    r = rs[0]
    assert r.source_type == "agrifood" and r.cook_minutes == 30 and r.servings == 2
    assert [(i.name, i.amount, i.unit, i.group) for i in r.ingredients[:2]] == [("김치", 200, "g", "주재료"), ("두부", 0.5, "모", "부재료")]
    assert r.ingredients[2].estimated and len(r.ingredients) == 3       # 양 없는 '고명'은 뺀다
    assert r.steps[0].body.startswith("김치를 볶는다.") and "팁" in r.steps[0].body
    assert r.steps[1].timer_seconds == 900


def test_no_key_returns_nothing(monkeypatch):
    monkeypatch.setattr(config, "AGRIFOOD_STEP_KEY", "")
    assert asyncio.run(agrifood.search("김치찌개")) == []


def test_korean_merges_and_survives_one_failure(monkeypatch, api):
    async def boom(q, n):
        raise httpx.ConnectError("x")
    monkeypatch.setattr(korean.mafra, "search", boom)
    assert [r.title for r in asyncio.run(korean.search("김치찌개", 5))][0] == "김치찌개"
