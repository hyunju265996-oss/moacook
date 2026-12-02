from app.adapters.mafra import parse_ingredients, parse_steps, to_recipe

ING = "재료 닭가슴살(60g), 애호박(30g), 미나리(20g), 청양고추(3g), 두부(60g)\n김치(120g), 참기름(20g)\n육수 다시마(5g), 물(300g)"


def test_parse_ingredients_real_sample():
    ing = parse_ingredients(ING)
    d = {i.name: (i.amount, i.unit) for i in ing}
    assert d["닭가슴살"] == (60, "g") and d["물"] == (300, "g") and len(ing) == 9


def test_parse_with_paren_second_unit_and_fraction():
    ing = parse_ingredients("새송이버섯 20g(3개), 대두유 20g(1⅓큰술), 소금 약간")
    d = {i.name: i for i in ing}
    assert d["새송이버섯"].amount == 20 and d["새송이버섯"].unit == "g"
    assert d["소금"].estimated and d["소금"].amount > 0      # 약간 → 숫자 기준표


def test_steps_numbering_and_timer():
    raw = {"MANUAL01": "1. 육수 재료를 넣고 중간 불로 끓인 뒤 \n체에 걸러 육수를 만든다.",
           "MANUAL02": "2. 닭가슴살은 채 썬 뒤 물에 넣고 \n삶는다. 10분 끓인다", "MANUAL_IMG02": "http://x/y.png"}
    st = parse_steps(raw)
    assert [s.no for s in st] == [1, 2] and st[1].timer_seconds == 600
    assert st[0].image_url is None and st[1].image_type == "real_photo"


def test_to_recipe_unverified_allergy():
    r = to_recipe({"RCP_SEQ": "271", "RCP_NM": "닭가슴살 김치국", "RCP_PARTS_DTLS": ING, "RCP_WAY2": "끓이기"})
    assert r.id == "271" and not r.allergens_verified and r.method == "끓이기"
    assert to_recipe({}) is None


REAL = "●주재료 : 배추  70g(1/10개 ), 석류즙  10g(2작은술 ), 소금  5g(1/2작은술 )\n●양념 : 무  10g(3cm), 미나리  10g, 쪽파  10g(1개 ), 다진 마늘  5g(1작은술 ), 다진 생강  5g(1작은술 ), 새우젓국  15g(1큰술 )"


def test_parse_bullet_group_format_from_real_response():
    ing = parse_ingredients(REAL)
    d = {i.name: i for i in ing}
    assert len(ing) == 9
    assert d["배추"].amount == 70 and d["배추"].group == "주재료"
    assert d["다진 마늘"].group == "양념" and d["미나리"].unit == "g"


def test_real_data_edge_forms():
    ing = {i.name: i for i in parse_ingredients("호박잎(5장), 닭고기(가슴살, 120g), 대추(3알)\n버터15g, 우유(370㎖), 식초 약간")}
    assert ing["호박잎"].unit == "장" and ing["대추"].unit == "알"
    assert ing["닭고기(가슴살)"].amount == 120 and ing["버터"].amount == 15
    assert ing["우유"].unit == "㎖" and ing["식초"].estimated
