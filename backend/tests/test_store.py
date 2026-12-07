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
                             {"step_no": 2, "url": "http://i/2", "image_type": "real_photo", "license": "CC"},
                             {"step_no": None, "url": "http://i/cover", "image_type": "real_photo", "license": "CC"}],
           "recipe_allergens": [{"verified": False, "allergens": {"code": "egg"}}]}
    r = mk(lambda req: httpx.Response(200, json=[row])).get(row["id"])
    assert [s.no for s in r.steps] == [1, 2] and r.ingredients[0].amount == 100
    assert r.steps[0].image_url is None and r.steps[1].image_url == "http://i/2" and r.cover_image == "http://i/cover"
    assert r.allergens == ["egg"] and r.allergens_verified is False


def test_get_rejects_non_uuid():
    assert mk(lambda req: httpx.Response(500)).get("1; drop table") is None


def test_by_ingredients_rpc_payload_and_sanitize():
    seen = {}

    def h(req):
        import json
        if req.url.path.endswith("/rpc/recipes_by_ingredients"):
            seen["path"] = req.url.path; seen["body"] = json.loads(req.content)
            return httpx.Response(200, json=[{"id": "1", "title": "두부조림", "category": "반찬",
                                              "matched": 2, "total": 5, "matched_names": ["두부", "달걀"]}])
        if req.url.path.endswith("/recipe_ingredients"):
            return httpx.Response(200, json=[{"recipe_id": "1", "name": "두부", "sort_order": 0},
                                             {"recipe_id": "1", "name": "달걀", "sort_order": 1},
                                             {"recipe_id": "1", "name": "간장", "sort_order": 2}])
        return httpx.Response(200, json=[])             # 이름에 재료가 들어간 레시피 조회

    out = mk(h).by_ingredients(["두부%", "계란;", " "], ["egg"], 5)
    assert seen["path"].endswith("/rpc/recipes_by_ingredients")
    assert seen["body"] == {"items": ["두부", "계란;"], "exclude_allergens": ["egg"], "max_results": 50}
    assert out[0]["id"] == "1" and out[0]["title_hit"] is True and out[0]["extras"] == ["달걀"]


def test_supabase_by_ingredients_falls_back_when_ingredient_lookup_fails():
    def h(req):
        if req.url.path.endswith("/rpc/recipes_by_ingredients"):
            return httpx.Response(200, json=[{"id": "1", "title": "두부조림", "category": "반찬",
                                              "matched": 1, "total": 5, "matched_names": ["두부"]}])
        return httpx.Response(500, text="boom")

    assert mk(h).by_ingredients(["두부"], [], 5)[0]["id"] == "1"


def test_memory_by_ingredients_rank_and_allergy():
    from app.models import Recipe, Ingredient
    I = lambda n: Ingredient(name=n, amount=1, unit="g")
    a = Recipe(id="a", title="A", source_type="own", ingredients=[I("두부"), I("달걀"), I("파")], allergens=["egg"])
    b = Recipe(id="b", title="B", source_type="own", ingredients=[I("두부"), I("달걀")])
    c = Recipe(id="c", title="C", source_type="own", ingredients=[I("두부")])
    m = store.MemoryStore([a, b, c])
    assert {d["id"] for d in m.by_ingredients(["두부", "달걀"])} == {"a", "b", "c"}
    assert [d["id"] for d in m.by_ingredients(["두부", "달걀"])][:2] in (["a", "b"], ["b", "a"])   # 둘 다 있는 레시피가 먼저
    assert [d["id"] for d in m.by_ingredients(["두부", "달걀"], ["egg"])] == ["b", "c"]


def test_ingredient_focus_prefers_recipes_where_the_item_is_the_main_ingredient():
    from app.models import Recipe, Ingredient
    I = lambda n: Ingredient(name=n, amount=1, unit="g")
    tofu = Recipe(id="t", title="두부조림", source_type="own", ingredients=[I("두부"), I("간장"), I("고춧가루"), I("대파")])
    garnish = Recipe(id="g", title="순두부 해물전골", source_type="own",
                     ingredients=[I("오징어"), I("새우"), I("바지락"), I("무"), I("애호박"), I("순두부"), I("물")])
    minor = Recipe(id="m", title="비빔밥", source_type="own",
                   ingredients=[I("밥"), I("시금치"), I("콩나물"), I("당근"), I("애호박"), I("소고기"), I("두부"), I("고추장")])
    tofu_kimchi = Recipe(id="k", title="두부김치", source_type="own", ingredients=[I("두부"), I("김치"), I("돼지고기"), I("참기름")])
    out = store.MemoryStore([minor, garnish, tofu, tofu_kimchi]).by_ingredients(["두부"])
    ids = [d["id"] for d in out]
    assert ids[:2] == ["k", "t"] or ids[:2] == ["t", "k"]       # 이름에 두부가 들어간 레시피가 먼저
    assert "m" not in ids                                         # 두부가 부재료인 비빔밥은 뺀다
    assert out[0]["title_hit"] is True


def test_ingredient_focus_lists_extra_ingredients_and_ignores_pantry_staples():
    from app.models import Recipe, Ingredient
    I = lambda n: Ingredient(name=n, amount=1, unit="g")
    egg = Recipe(id="e", title="계란말이", source_type="own", ingredients=[I("달걀"), I("당근"), I("소금"), I("식용유")])
    out = store.MemoryStore([egg]).by_ingredients(["계란"])        # 계란=달걀 동의어
    assert out and out[0]["extras"] == ["당근"] and out[0]["focus"] == 0.5


def test_cover_falls_back_to_last_step_image():
    row = {"id": "a" * 8 + "-" + "b" * 4 + "-" + "c" * 4 + "-" + "d" * 4 + "-" + "e" * 12, "title": "t", "source_type": "mafra", "category": "밥",
           "recipe_ingredients": [], "recipe_allergens": [],
           "recipe_steps": [{"step_no": 1, "body": "a"}, {"step_no": 2, "body": "b"}],
           "recipe_images": [{"step_no": 1, "url": "http://i/1", "image_type": "real_photo", "license": "x"},
                             {"step_no": 2, "url": "http://i/2", "image_type": "real_photo", "license": "x"}]}
    r = mk(lambda req: httpx.Response(200, json=[row])).get(row["id"])
    assert r.cover_image == "http://i/2"


def test_mafra_step_images_cannot_point_to_another_recipe_or_step():
    base = "https://www.foodsafetykorea.go.kr/uploadimg/cook/"
    steps = [{"step_no": n, "body": "끓인다"} for n in range(1, 5)]
    filenames = ["20_00272_1.png", "20_00274_2.png", "20_00272_4.png", "10_00272_2.png"]
    row = {
        "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "external_id": "272",
        "title": "완자김치찌개", "source_type": "mafra", "recipe_steps": steps,
        "recipe_images": [
            {"step_no": n, "url": base + filename, "image_type": "real_photo", "license": "CC"}
            for n, filename in enumerate(filenames, 1)
        ],
    }
    recipe = mk(lambda req: httpx.Response(200, json=[row])).get(row["id"])
    assert [s.image_url for s in recipe.steps] == [base + filenames[0], None, None, None]


def test_photo_for_prefers_exact_then_closest_title():
    from app.store import _pick_photo
    c = [("1", "김치볶음밥", "u1"), ("2", "김치볶음밥 레시피 특별", "u2"), ("3", "된장찌개", "u3")]
    assert _pick_photo("김치 볶음밥", c) == {"id": "1", "title": "김치볶음밥", "url": "u1", "exact": True}
    near = _pick_photo("김치볶음", c)
    assert near["id"] == "1" and near["exact"] is False
    assert _pick_photo("카레", c) is None
