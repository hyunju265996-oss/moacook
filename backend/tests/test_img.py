from fastapi.testclient import TestClient
from app.main import app

c = TestClient(app)


def test_img_rejects_other_hosts():
    assert c.get("/api/img", params={"u": "http://evil.example.com/a.png"}).status_code == 400
    assert c.get("/api/img", params={"u": "file:///etc/passwd"}).status_code == 400
