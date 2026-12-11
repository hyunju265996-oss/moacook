"""LLM 호출(키는 서버 환경변수에만). 실패하면 None을 돌려줘 호출한 쪽이 규칙 기반 답으로 대신한다."""
import json
import re
import httpx
from .. import config


last_error = {"msg": ""}          # 마지막 실패 이유(키 값은 담지 않음). 진단용으로 /api/chat 응답에 짧게 싣는다.


def _fail(msg: str):
    last_error["msg"] = msg[:160]
    return None


PREFER = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b", "llama-3.1-8b-instant",
          "meta-llama/llama-4-scout-17b-16e-instruct", "qwen/qwen3-32b"]
BACKUP = "openai/gpt-oss-20b"
_model = {"use": ""}              # 설정한 모델이 없을 때 계정에서 쓸 수 있는 모델로 대신 고른 값


def model() -> str:
    return _model["use"] or config.LLM_MODEL


async def _pick_model(c: httpx.AsyncClient) -> str:
    """OpenAI 호환 /models 목록에서 쓸 수 있는 채팅 모델을 고른다(404 'model not found' 대응)."""
    try:
        r = await c.get(config.LLM_BASE_URL.rstrip("/") + "/models", headers={"Authorization": f"Bearer {config.LLM_API_KEY}"})
        ids = [m.get("id", "") for m in r.json().get("data", [])] if r.status_code == 200 else []
    except (httpx.HTTPError, ValueError):
        return ""
    ids = [i for i in ids if i and not re.search(r"whisper|tts|guard|embed|prompt-guard|orpheus|playai", i, re.I)]
    for p in PREFER:
        if p in ids and p != config.LLM_MODEL:
            return p
    return next((i for i in ids if i != config.LLM_MODEL), "")


def _extra(m: str, need: int | None = None) -> dict:
    """gpt-oss 계열은 생각에 글자를 쓰므로 생각을 낮추고 여유 있게 받는다."""
    d = {"reasoning_effort": "low", "max_tokens": 1800} if "gpt-oss" in m else {"max_tokens": 700}
    if need:
        d["max_tokens"] = max(d["max_tokens"], need + (1100 if "gpt-oss" in m else 0))
    return d


def enabled() -> bool:
    return bool(config.LLM_API_KEY and config.LLM_MODEL)


async def complete(system: str, user: str, client: httpx.AsyncClient | None = None,
                   max_tokens: int | None = None) -> str | None:
    if not enabled():
        return None
    own = client is None
    c = client or httpx.AsyncClient(timeout=config.LLM_TIMEOUT)
    try:
        if config.LLM_PROVIDER == "anthropic":
            r = await c.post("https://api.anthropic.com/v1/messages",
                             headers={"x-api-key": config.LLM_API_KEY, "anthropic-version": "2023-06-01"},
                             json={"model": config.LLM_MODEL, "max_tokens": max_tokens or 600, "system": system,
                                   "messages": [{"role": "user", "content": user}]})
            if r.status_code >= 400:
                return _fail(f"http {r.status_code}: {r.text[:120]}")
            last_error["msg"] = ""
            return "".join(b.get("text", "") for b in r.json().get("content", []))
        r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                         headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                         json={"model": model(), **_extra(model(), max_tokens), "temperature": 0.3,
                               "response_format": {"type": "json_object"},
                               "messages": [{"role": "system", "content": system},
                                            {"role": "user", "content": user}]})
        if r.status_code >= 400 and "response_format" in r.text:      # 모델이 JSON 모드를 못 쓰면 일반 모드로 한 번 더
            r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                             headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                             json={"model": model(), **_extra(model(), max_tokens), "temperature": 0.3,
                                   "messages": [{"role": "system", "content": system},
                                                {"role": "user", "content": user}]})
        if r.status_code == 404 and "model" in r.text.lower() and not _model["use"]:
            alt = await _pick_model(c)
            if alt:
                _model["use"] = alt
                r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                                 headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                                 json={"model": alt, **_extra(alt, max_tokens), "temperature": 0.3,
                                       "response_format": {"type": "json_object"},
                                       "messages": [{"role": "system", "content": system},
                                                    {"role": "user", "content": user}]})
        if r.status_code == 429 and model() != BACKUP and "groq.com" in config.LLM_BASE_URL:
            # 호출 한도에 걸리면 이번 한 번만 작은 모델로 답한다(모델마다 한도가 따로 있다).
            r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                             headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                             json={"model": BACKUP, **_extra(BACKUP, max_tokens), "temperature": 0.3,
                                   "response_format": {"type": "json_object"},
                                   "messages": [{"role": "system", "content": system},
                                                {"role": "user", "content": user}]})
        if r.status_code >= 400:
            return _fail(f"http {r.status_code} (모델 {model()}): {r.text[:120]}")
        last_error["msg"] = ""
        return r.json()["choices"][0]["message"]["content"]
    except httpx.HTTPError as e:
        return _fail(f"network: {type(e).__name__}")
    except (KeyError, IndexError, ValueError):
        return _fail("bad response shape")
    finally:
        if own:
            await c.aclose()


def parse_json(text: str | None) -> dict | None:
    """모델 답에서 첫 JSON 객체를 꺼낸다(코드펜스·앞뒤 말 허용)."""
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0), strict=False)      # 문자열 안 줄바꿈 허용
        return d if isinstance(d, dict) else None
    except ValueError:
        return None
