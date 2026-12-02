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
    async def fake(system, user, client=None): return out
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
