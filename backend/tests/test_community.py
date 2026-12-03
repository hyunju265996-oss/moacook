from fastapi.testclient import TestClient
from app.main import app
from app.services import community as cm, limits

c = TestClient(app)
H = {"X-Device": "device-aaaa-1111"}
H2 = {"X-Device": "device-bbbb-2222"}


def setup_function():
    cm.use(None, cm.MemoryCommunity()); limits.reset()


def test_post_comment_delete_flow():
    r = c.post("/api/community/posts", json={"nickname": "쿡초보", "title": "제육볶음 삼겹살?", "body": "삼겹살로 쓰시는 분 계세요?"}, headers=H)
    pid = r.json()["post"]["id"]; assert r.json()["post"]["mine"] is True and r.json()["persistent"] is False
    assert c.post(f"/api/community/posts/{pid}/comments", json={"nickname": "고수", "body": "저는 앞다리살이요"}, headers=H2).status_code == 200
    d = c.get(f"/api/community/posts/{pid}", headers=H2).json()
    assert d["post"]["mine"] is False and d["comments"][0]["mine"] is True and "device" not in d["post"]
    lst = c.get("/api/community/posts", headers=H).json()["posts"]
    assert lst[0]["comments"] == 1 and lst[0]["mine"] is True
    assert c.delete(f"/api/community/posts/{pid}", headers=H2).status_code == 403
    assert c.delete(f"/api/community/posts/{pid}", headers=H).status_code == 200
    assert c.get(f"/api/community/posts/{pid}", headers=H).status_code == 404


def test_validation_and_limits():
    assert c.post("/api/community/posts", json={"nickname": "a", "title": "x", "body": "y"}, headers=H).status_code == 422
    assert c.post("/api/community/posts", json={"nickname": "쿡초보", "title": "x", "body": "y"}).status_code == 400
    for i in range(4):
        assert c.post("/api/community/posts", json={"nickname": "쿡초보", "title": f"t{i}", "body": "b"}, headers=H).status_code == 200
    assert c.post("/api/community/posts", json={"nickname": "쿡초보", "title": "t", "body": "b"}, headers=H).status_code == 429


def test_comment_on_missing_post():
    assert c.post("/api/community/posts/nope/comments", json={"nickname": "쿡초보", "body": "hi"}, headers=H).status_code == 404
