import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.models import Recipe, Step
from app import store
from app.services.recipes import hybrid_search
from app.adapters import mafra, spoonacular


def R(i, t, src="own", alg=(), ver=True):
    return Recipe(id=i, title=t, source_type=src, allergens=list(alg), allergens_verified=ver,
                  steps=[Step(no=1, body="볶는다"), Step(no=2, body="담는다")])


def run(c):
    return asyncio.run(c)


def test_own_first_and_dedupe():
    own = lambda q, n: [R("1", "김치볶음밥")]
    async def kr(q, n): return [R("m1", "김치 볶음밥", "mafra"), R("m2", "된장찌개", "mafra")]
    out = run(hybrid_search("김치", own, kr, kr, limit=3))
    assert [r.id for r in out["recipes"]] == ["1", "m2"]


def test_external_failure_falls_back():
    own = lambda q, n: [R("1", "계란말이")]
    async def bad(q, n): raise RuntimeError("down")
    out = run(hybrid_search("계란", own, bad, bad, limit=3))
    assert out["recipes"][0].id == "1" and "external_failed" in out["notes"]


def test_allergy_excluded_and_unverified_flagged():
    own = lambda q, n: [R("1", "a", alg=["egg"]), R("2", "b", ver=False), R("3", "c")]
    async def none(q, n): return []
    out = run(hybrid_search("x", own, none, none, user_allergens={"egg"}, limit=5))
    assert [r.id for r in out["recipes"]] == ["2", "3"]
    assert out["allergy_unverified"] == ["2"]


def test_adapters_without_key_return_empty():
    assert run(mafra.search("김치")) == []
    assert run(spoonacular.search("pasta")) == []
    assert spoonacular.to_recipe({"id": 1, "title": "x", "readyInMinutes": 10}).cook_minutes == 10
    assert mafra.to_recipe({}) is None


def test_cooking_flow():
    store.load([R("1", "김치볶음밥")])
    c = TestClient(app)
    s = c.post("/api/cooking/start", params={"recipe_id": "1"}).json()
    sid = s["session_id"]
    assert c.patch(f"/api/cooking/{sid}/progress", json={"current_step": 9}).json()["current_step"] == 2
    q = c.post(f"/api/cooking/{sid}/question", json={"text": "얼마나 볶아요?"}).json()
    assert q["grounds"] == ["담는다"] and q["resume_step"] == 2
    assert c.post(f"/api/cooking/{sid}/complete").json()["status"] == "done"
    assert c.get("/api/recipes/nope").status_code == 404


def test_allergies_roundtrip_and_chat_context():
    store.load([R("1", "김치볶음밥")])
    c = TestClient(app)
    assert c.put("/api/profile/allergies", json={"allergens": ["milk", "egg", "egg"]}).json()["allergens"] == ["egg", "milk"]
    ctx = c.post("/api/chat", json={"message": "?", "recipe_id": "1", "current_step": 2}).json()
    assert "[현재 단계 2] 담는다" in ctx["context"]


def test_app_html_revalidates_after_deploy():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    revalidated = TestClient(app).get("/", headers={"If-None-Match": response.headers["etag"]})
    assert revalidated.status_code == 304
    assert revalidated.headers["cache-control"] == "no-cache"
