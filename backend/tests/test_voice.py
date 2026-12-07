from app.routers.chat import clean_followup, default_followup, ing_tokens
from app.models import ChatRequest, Recipe


def test_followup_is_sanitised():
    assert clean_followup({"q": "볼까요?", "yes": "두부조림 재료 알려줘", "no": ""}, "답")["yes"] == "두부조림 재료 알려줘"
    assert clean_followup({"q": "볼까요?", "yes": ""}) is None
    assert clean_followup("x") is None


def test_default_followup_only_for_single_candidate():
    r = Recipe(id="1", title="두부조림", source_type="own")
    assert default_followup([r])["yes"] == "두부조림 재료 알려줘"
    assert default_followup([r, r]) is None


def test_chat_request_voice_flag_defaults_false():
    assert ChatRequest(message="응").voice is False
    assert ChatRequest(message="응", voice=True).voice is True


def test_ing_tokens_strip_particles():
    assert ing_tokens("냉장고에 두부랑 계란이") == ["두부", "계란"]
    assert ing_tokens("오이 감자") == ["오이", "감자"]
