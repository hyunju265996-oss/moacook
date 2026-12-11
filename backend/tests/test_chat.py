import json
from fastapi.testclient import TestClient
from app.main import app
from app.models import Recipe, Step, Ingredient
from app import store, config
from app.services import llm, limits

c = TestClient(app)


def setup_function():
    limits.reset()
    store.load([
        Recipe(id="a1", title="초코케이크", source_type="mafra", category="후식",
               ingredients=[Ingredient(name="초콜릿", amount=100, unit="g")], steps=[Step(no=1, body="녹인다")]),
        Recipe(id="b2", title="김치찌개", source_type="mafra", category="국&찌개",
               ingredients=[Ingredient(name="김치", amount=200, unit="g")], steps=[Step(no=1, body="끓인다")]),
    ])


def test_rule_fallback_without_key(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    d = c.post("/api/chat", json={"message": "초코케이크 레시피"}).json()
    assert d["ai"] is False and d["recipe_ids"] == ["a1"] and d["tier"] == "doc"


def test_no_match_is_none_tier(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    d = c.post("/api/chat", json={"message": "트러플리조또 레시피"}).json()
    assert d["tier"] == "none" and d["recipe_ids"] == []


def _llm(monkeypatch, out):
    monkeypatch.setattr(config, "LLM_API_KEY", "k"); monkeypatch.setattr(config, "LLM_MODEL", "m")
    async def fake(system, user, client=None, **kw): return out
    monkeypatch.setattr(llm, "complete", fake)


def test_llm_grounded_and_ids_filtered(monkeypatch):
    _llm(monkeypatch, "```json\n" + json.dumps({"answer": "초코케이크가 있어요.", "recipe_ids": ["a1", "zzz"], "grounded": True}) + "\n```")
    d = c.post("/api/chat", json={"message": "초코케이크 알려줘"}).json()
    assert d["ai"] is True and d["recipe_ids"] == ["a1"] and d["tier"] == "doc"


def test_llm_ungrounded_is_general(monkeypatch):
    _llm(monkeypatch, json.dumps({"answer": "일반 상식이에요", "recipe_ids": ["a1"], "grounded": False}))
    d = c.post("/api/chat", json={"message": "계란 삶는 시간"}).json()
    assert d["tier"] == "general"


def test_llm_garbage_falls_back(monkeypatch):
    _llm(monkeypatch, "죄송합니다 JSON 아님")
    d = c.post("/api/chat", json={"message": "김치찌개"}).json()
    assert d["ai"] is False and d["recipe_ids"] == ["b2"]


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", ""); monkeypatch.setattr(config, "RATE_PER_MIN", 2)
    for _ in range(2):
        assert c.post("/api/chat", json={"message": "김치찌개"}).status_code == 200
    assert c.post("/api/chat", json={"message": "김치찌개"}).status_code == 429


def test_daily_llm_cap_falls_back(monkeypatch):
    _llm(monkeypatch, json.dumps({"answer": "x", "recipe_ids": [], "grounded": False}))
    monkeypatch.setattr(config, "LLM_DAILY_CAP", 0)
    assert c.post("/api/chat", json={"message": "김치찌개"}).json()["ai"] is False


def test_input_limits():
    assert c.post("/api/chat", json={"message": "a" * 301}).status_code == 422
    assert c.post("/api/chat", json={"message": ""}).status_code == 422


def test_health_reports_llm(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", ""); assert c.get("/health").json() == {"ok": True, "llm": False}


def _store_foods():
    store.load([
        Recipe(id="p1", title="해물파전", source_type="mafra", steps=[Step(no=1, body="부친다")]),
        Recipe(id="p2", title="김치전", source_type="mafra", steps=[Step(no=1, body="부친다")]),
        Recipe(id="j1", title="호박죽", source_type="mafra", steps=[Step(no=1, body="끓인다")]),
        Recipe(id="t1", title="매운닭볶음탕", source_type="mafra", steps=[Step(no=1, body="끓인다")]),
        Recipe(id="c1", title="콩나물국", source_type="mafra", steps=[Step(no=1, body="끓인다")]),
    ])


def test_situation_rainy_rule_answer(monkeypatch):
    _store_foods(); monkeypatch.setattr(config, "LLM_API_KEY", "")
    d = c.post("/api/chat", json={"message": "비오는 날 먹으면 좋은 음식 추천해줘"}).json()
    assert set(d["recipe_ids"]) <= {"p1", "p2"} and d["recipe_ids"] and "비 오는 날" in d["answer"]


def test_situation_upset_stomach_avoids_heavy(monkeypatch):
    _store_foods(); monkeypatch.setattr(config, "LLM_API_KEY", "")
    d = c.post("/api/chat", json={"message": "속이 안좋아서 그러는데 속이 괜찮아지는 메뉴 추천해줘"}).json()
    assert "t1" not in d["recipe_ids"] and "j1" in d["recipe_ids"]


def test_actions_validated_against_recipe(monkeypatch):
    out = {"answer": "어묵으로 바꿨어요", "recipe_ids": [], "grounded": True, "actions": [
        {"t": "sub", "from": "두부", "to": "어묵", "ratio": 99},
        {"t": "rm", "name": "없는재료"},
        {"t": "rm", "name": "대파"},
        {"t": "evil", "x": 1}]}
    _llm(monkeypatch, json.dumps(out, ensure_ascii=False))
    body = {"message": "두부 대신 어묵으로 바꿔줘", "recipe": {"title": "찌개", "ingredients": [
        {"name": "두부", "amount": 1, "unit": "모"}, {"name": "대파", "amount": 1, "unit": "대"}], "steps": ["끓인다"]}}
    d = c.post("/api/chat", json=body).json()
    assert d["actions"] == [{"t": "sub", "from": "두부", "to": "어묵", "ratio": 5.0}, {"t": "rm", "name": "대파"}]
    assert d["tier"] == "doc" and d["recipe_ids"] == []


def test_recipe_ctx_does_not_pull_other_recipes(monkeypatch):
    _store_foods(); _llm(monkeypatch, json.dumps({"answer": "x", "recipe_ids": ["p1"], "grounded": True, "actions": []}))
    body = {"message": "파전 어때", "recipe": {"title": "찌개", "ingredients": [], "steps": []}}
    assert c.post("/api/chat", json=body).json()["recipe_ids"] == []


def test_model_fallback_on_404(monkeypatch):
    import asyncio, httpx
    from app import config
    from app.services import llm
    config.LLM_API_KEY, config.LLM_MODEL, config.LLM_PROVIDER = "k", "nope", "openai"
    llm._model["use"] = ""
    seen = []

    def handler(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "whisper-large"}, {"id": "llama-3.1-8b-instant"}]})
        body = req.read().decode()
        seen.append("nope" in body)
        if '"nope"' in body:
            return httpx.Response(404, json={"error": {"message": "The model `nope` does not exist"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":"ok"}'}}]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await llm.complete("s", "u", client=c)
    out = asyncio.run(run())
    assert '"answer"' in out and llm.model() == "llama-3.1-8b-instant"
    llm._model["use"] = ""


def test_menu_and_followup_use_recipe_details(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    first = c.post("/api/chat", json={"message": "김치찌개 만드는 법 알려줘"}).json()
    assert "김치 200g" in first["answer"] and "끓인다" in first["answer"]
    assert first["recipes"][0]["id"] == "b2"
    followup = c.post("/api/chat", json={"message": "재료는?", "history": [
        {"role": "user", "text": "김치찌개 만드는 법 알려줘"},
        {"role": "bot", "text": first["answer"]},
    ]}).json()
    assert "김치 200g" in followup["answer"]


def test_external_recipe_includes_photo_and_steps(monkeypatch):
    from app.adapters import mafra

    async def search(query, limit):
        assert query == "두부계란죽"
        return [mafra.to_recipe({
            "RCP_SEQ": "16", "RCP_NM": query, "RCP_PARTS_DTLS": "두부 50g",
            "ATT_FILE_NO_MK": "http://www.foodsafetykorea.go.kr/cover.png",
            "MANUAL01": "두부를 끓인다.",
        })]
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(mafra, "search", search)
    data = c.post("/api/chat", json={"message": "두부계란죽 레시피"}).json()
    assert data["recipe_ids"] == ["16"]
    assert data["recipes"][0]["cover_image"].endswith("/cover.png")
    assert "두부를 끓인다" in data["answer"]


def test_database_failure_message_is_replaced(monkeypatch):
    _llm(monkeypatch, json.dumps({"answer": "요청하신 메뉴가 DB에 없어요."}))
    data = c.post("/api/chat", json={"message": "트러플 리조또 레시피"}).json()
    assert "DB" not in data["answer"] and data["answer"]


def test_food_safety_health_checks_configuration_and_connectivity(monkeypatch):
    from app.adapters import mafra

    monkeypatch.setattr(config, "MAFRA_API_KEY", "")
    assert c.get("/health/food-safety").json() == {
        "configured": False, "ok": False, "status": "missing_key"
    }

    async def fetch_rows(query, limit):
        assert query is None and limit == 1
        return [{"RCP_NM": "두부죽"}]

    monkeypatch.setattr(config, "MAFRA_API_KEY", "test-secret")
    monkeypatch.setattr(mafra, "fetch_rows", fetch_rows)
    response = c.get("/health/food-safety")
    assert response.json() == {"configured": True, "ok": True, "status": "connected"}
    assert "test-secret" not in response.text


def test_menu_phrasings_return_same_recipe_choices(monkeypatch):
    store.load([Recipe(id=rid, title=title, source_type="mafra", steps=[Step(no=1, body="끓인다")])
                for rid, title in [("tuna", "참치김치찌개"), ("basic", "김치찌개"), ("pork", "돼지고기김치찌개")]])

    async def unexpected_selection(*args, **kwargs):
        raise AssertionError("The user should choose from the matching recipes")

    _llm(monkeypatch, "")
    monkeypatch.setattr(llm, "complete", unexpected_selection)
    for message in ["김치찌개", "김치찌개 만드는 법 알려줘", "김치찌개 레시피"]:
        data = c.post("/api/chat", json={"message": message}).json()
        assert data["recipe_ids"] == ["basic", "tuna", "pork"]
        assert [r["id"] for r in data["recipes"]] == data["recipe_ids"]


def test_rate_limited_model_falls_back_to_backup(monkeypatch):
    import asyncio, json, httpx
    from app import config
    from app.services import llm

    monkeypatch.setattr(config, "LLM_API_KEY", "test")
    monkeypatch.setattr(config, "LLM_MODEL", "openai/gpt-oss-120b")
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setitem(llm._model, "use", "")
    seen = []

    def handler(request):
        seen.append(json.loads(request.content)["model"])
        if len(seen) == 1:
            return httpx.Response(429, text="rate limit")
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await llm.complete("s", "u", client=c)

    assert asyncio.run(run()) == "ok"
    assert seen == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
