"""LLM 호출(키는 서버 환경변수에만). 실패하면 None을 돌려줘 호출한 쪽이 규칙 기반 답으로 대신한다."""
import json
import re
import httpx
from .. import config


last_error = {"msg": ""}          # 마지막 실패 이유(키 값은 담지 않음). 진단용으로 /api/chat 응답에 짧게 싣는다.


def _fail(msg: str):
    last_error["msg"] = msg[:160]
    return None


def enabled() -> bool:
    return bool(config.LLM_API_KEY and config.LLM_MODEL)


async def complete(system: str, user: str, client: httpx.AsyncClient | None = None) -> str | None:
    if not enabled():
        return None
    own = client is None
    c = client or httpx.AsyncClient(timeout=config.LLM_TIMEOUT)
    try:
        if config.LLM_PROVIDER == "anthropic":
            r = await c.post("https://api.anthropic.com/v1/messages",
                             headers={"x-api-key": config.LLM_API_KEY, "anthropic-version": "2023-06-01"},
                             json={"model": config.LLM_MODEL, "max_tokens": 600, "system": system,
                                   "messages": [{"role": "user", "content": user}]})
            if r.status_code >= 400:
                return _fail(f"http {r.status_code}: {r.text[:120]}")
            last_error["msg"] = ""
            return "".join(b.get("text", "") for b in r.json().get("content", []))
        r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                         headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                         json={"model": config.LLM_MODEL, "max_tokens": 700, "temperature": 0.3,
                               "response_format": {"type": "json_object"},
                               "messages": [{"role": "system", "content": system},
                                            {"role": "user", "content": user}]})
        if r.status_code >= 400 and "response_format" in r.text:      # 모델이 JSON 모드를 못 쓰면 일반 모드로 한 번 더
            r = await c.post(config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
                             headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                             json={"model": config.LLM_MODEL, "max_tokens": 700, "temperature": 0.3,
                                   "messages": [{"role": "system", "content": system},
                                                {"role": "user", "content": user}]})
        if r.status_code >= 400:
            return _fail(f"http {r.status_code}: {r.text[:120]}")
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
