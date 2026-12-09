import json, httpx
from scripts import import_mafra as im

SAMPLE = {"COOKRCP01": {"row": [{
    "RCP_SEQ": "1", "RCP_NM": "계란볶음밥", "RCP_PAT2": "밥", "RCP_WAY2": "볶기",
    "RCP_PARTS_DTLS": "●주재료 : 밥 200g(1공기), 달걀 50g(1개), 우유 30g(2큰술)",
    "MANUAL01": "1. 달걀을 푼다.", "MANUAL_IMG01": "http://x/1.png",
    "MANUAL02": "2. 5분 볶는다.", "ATT_FILE_NO_MAIN": "http://x/m.png"}]}}


def test_dry_run_and_allergy_guess(tmp_path):
    p = tmp_path / "a.json"; p.write_text(json.dumps(SAMPLE))
    st = im.run(str(p), None)
    assert st["usable"] == 1 and st["ingredients"] == 3 and st["steps"] == 2 and st["images"] == 2
    assert im.guess_allergens(["달걀", "우유"]) == {"egg", "milk"}


def test_upload_is_idempotent_shape(tmp_path):
    p = tmp_path / "a.json"; p.write_text(json.dumps(SAMPLE))
    calls = []

    def handler(req: httpx.Request):
        calls.append((req.method, req.url.path))
        if req.url.path.endswith("/allergens") and req.method == "GET":
            return httpx.Response(200, json=[{"id": i + 1, "code": c} for i, c in enumerate(im.ALLERGENS)])
        if req.url.path.endswith("/recipes") and req.method == "POST":
            assert "on_conflict=source_type" in str(req.url)
            return httpx.Response(201, json=[{"id": "uuid-1", "external_id": "1"}])
        return httpx.Response(204)

    s = im.Supa("https://x.supabase.co", "k", httpx.Client(transport=httpx.MockTransport(handler)))
    st = im.run(str(p), s)
    assert st["usable"] == 1 and any(m == "DELETE" for m, _ in calls)
    assert ("POST", "/rest/v1/recipe_steps") in calls


def test_fetch_all_pages_until_total():
    seen = []

    def handler(req: httpx.Request):
        start, end = map(int, req.url.path.rstrip("/").split("/")[-2:])
        seen.append((start, end))
        rows = [{**SAMPLE["COOKRCP01"]["row"][0], "RCP_SEQ": str(n)} for n in range(start, min(end, 3) + 1)]
        return httpx.Response(200, json={"COOKRCP01": {"total_count": "3", "row": rows,
                                                       "RESULT": {"CODE": "INFO-000"}}})

    rows = im.fetch_all("KEY", httpx.Client(transport=httpx.MockTransport(handler)), page=2)
    assert [r["RCP_SEQ"] for r in rows] == ["1", "2", "3"] and seen == [(1, 2), (3, 4)]
    assert im.run(rows, None)["usable"] == 3
