import json
from fastapi.testclient import TestClient
from app.main import app
from app.models import Recipe, Step, Ingredient
from app import store, config
from app.services import llm, limits, ai_recipe

c = TestClient(app)
GOOD = {"food": True, "title": "쌀국수", "category": "면", "cook_minutes": 30, "servings": 2, "tip": "숙주는 마지막에.",
        "ingredients": [{"name": "쌀국수면", "amount": 200, "unit": "g"}, {"name": "소고기", "amount": 150, "unit": "g"},
                        {"name": "숙주", "amount": 1, "unit": "줌"}, {"name": "피시소스", "amount": 2, "unit": "큰술"},
                        {"name": "소금", "amount": "약간", "unit": "g"}],
        "steps": ["면을 미지근한 물에 30분 불린다.", "육수를 10분 끓인다.", "면과 고기를 넣고 숙주를 올린다."]}


def setup_function():
    limits.reset()
    ai_recipe._cache.clear()
    store.load([Recipe(id="b2", title="김치찌개", source_type="mafra", ingredients=[Ingredient(name="김치", amount=200, unit="g")],
                       steps=[Step(no=1, body="끓인다")])])


def _llm(monkeypatch, out, calls):
    monkeypatch.setattr(config, "LLM_API_KEY", "k"); monkeypatch.setattr(config, "LLM_MODEL", "m")
    async def fake(system, user, client=None, **kw):
        calls.append(user); return out
    monkeypatch.setattr(llm, "complete", fake)


def test_validate_drops_vague_amounts_and_rejects_non_food():
    r = ai_recipe.validate("쌀국수", GOOD)
    assert r.ai_generated and [i.name for i in r.ingredients] == ["쌀국수면", "소고기", "숙주", "피시소스"]
    assert len(r.steps) == 3 and r.steps[0].no == 1
    assert ai_recipe.validate("자동차", {"food": False}) is None
    assert ai_recipe.validate("쌀국수", {**GOOD, "steps": ["한 단계"]}) is None


def test_generate_saves_and_reuses(monkeypatch):
    calls = []
    _llm(monkeypatch, json.dumps(GOOD), calls)
    d = c.post("/api/recipes/generate", json={"menu": "쌀국수"}).json()
    assert d["title"] == "쌀국수" and d["ai_generated"] is True and d["steps"]
    ai_recipe._cache.clear()                    # 서버 재시작해도 저장소에서 다시 찾는다
    d2 = c.post("/api/recipes/generate", json={"menu": "쌀 국수"}).json()
    assert d2["id"] == d["id"] and len(calls) == 1


def test_generate_404_without_llm(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    assert c.post("/api/recipes/generate", json={"menu": "쌀국수"}).status_code == 404


def test_chat_makes_ai_recipe_for_unknown_menu(monkeypatch):
    calls = []
    _llm(monkeypatch, json.dumps(GOOD), calls)
    monkeypatch.setattr(config, "MAFRA_API_KEY", "")
    d = c.post("/api/chat", json={"message": "쌀국수 만들고 싶어"}).json()
    assert d["recipes"] and d["recipes"][0]["ai_generated"] is True and "AI" in d["answer"]
    d = c.post("/api/chat", json={"message": "김치찌개 레시피"}).json()   # 공식 레시피가 있으면 AI를 부르지 않는다
    assert not any(r.get("ai_generated") for r in d["recipes"]) and len(calls) == 1


def test_supabase_save_ai_shape():
    import httpx
    calls = []
    U = "11111111-1111-1111-1111-111111111111"

    def handler(req: httpx.Request):
        calls.append((req.method, req.url.path, str(req.url.params)))
        p = req.url.path
        if req.method == "POST" and p.endswith("/recipes"):
            body = json.loads(req.content)[0]
            assert body["source_type"] == "own" and body["external_id"] == "ai:쌀국수"
            return httpx.Response(201, json=[{"id": U}])
        if req.method == "GET" and p.endswith("/allergens"):
            return httpx.Response(200, json=[{"id": 1, "code": "beef"}])
        if req.method == "GET" and p.endswith("/recipes"):
            return httpx.Response(200, json=[{"id": U, "title": "쌀국수", "source_type": "own", "external_id": "ai:쌀국수",
                                              "recipe_ingredients": [{"name": "소고기", "amount": 150, "unit": "g"}],
                                              "recipe_steps": [{"step_no": 1, "body": "끓인다"}], "recipe_images": [],
                                              "recipe_allergens": []}])
        return httpx.Response(201)

    s = store.SupabaseStore("https://x.supabase.co", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    r = s.save_ai("쌀국수", ai_recipe.validate("쌀국수", GOOD))
    assert r.id == U and r.ai_generated is True
    posted = [p for m, p, _ in calls if m == "POST"]
    assert posted == ["/rest/v1/recipes", "/rest/v1/recipe_ingredients", "/rest/v1/recipe_steps",
                      "/rest/v1/recipe_sources", "/rest/v1/recipe_allergens"]
