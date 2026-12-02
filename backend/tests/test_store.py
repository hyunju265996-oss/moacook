import httpx
from app import store


def mk(handler):
    return store.SupabaseStore("https://x.supabase.co", "k", httpx.Client(transport=httpx.MockTransport(handler)))


def test_search_escapes_filter_chars():
    seen = {}

    def h(req):
        seen["q"] = req.url.params["title"]
        return httpx.Response(200, json=[{"id": "1", "title": "김치찌개", "source_type": "mafra", "category": "국&찌개", "description": None}])

    out = mk(h).search("김치*,(x)")
    assert out[0].title == "김치찌개" and "*," not in seen["q"].replace("*김치", "").replace("x*", "")


def test_get_maps_children_and_hides_unlicensed_images():
    row = {"id": "a" * 8 + "-" + "b" * 4 + "-" + "c" * 4 + "-" + "d" * 4 + "-" + "e" * 12, "title": "t", "source_type": "mafra", "category": "밥",
           "recipe_ingredients": [{"name": "쌀", "amount": "100", "unit": "g", "grp": "주재료", "sort_order": 0}],
           "recipe_steps": [{"step_no": 2, "body": "b", "timer_seconds": 60}, {"step_no": 1, "body": "a", "timer_seconds": None}],
           "recipe_images": [{"step_no": 1, "url": "http://i/1", "image_type": "real_photo", "license": None},
                             {"step_no": 2, "url": "http://i/2", "image_type": "real_photo", "license": "CC"}],
           "recipe_allergens": [{"verified": False, "allergens": {"code": "egg"}}]}
    r = mk(lambda req: httpx.Response(200, json=[row])).get(row["id"])
    assert [s.no for s in r.steps] == [1, 2] and r.ingredients[0].amount == 100
    assert r.steps[0].image_url is None and r.steps[1].image_url == "http://i/2"
    assert r.allergens == ["egg"] and r.allergens_verified is False


def test_get_rejects_non_uuid():
    assert mk(lambda req: httpx.Response(500)).get("1; drop table") is None
