"""Synthesize the text already shown in chat."""
import os

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..services import limits

router = APIRouter(prefix="/api/voice")


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


@router.post("/speech")
async def speech(payload: SpeechRequest, request: Request):
    text = payload.text.strip()
    if not text:
        raise HTTPException(422, "읽을 내용이 없어요.")
    key = os.getenv("OPENAI_TTS_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise HTTPException(503, "AI 음성 연결이 아직 설정되지 않았어요.")

    client = request.client.host if request.client else "unknown"
    if not limits.allow_key(f"speech:{client}", 12) or not limits.allow_key("speech:total", 45):
        raise HTTPException(429, "잠시 후 다시 음성 안내를 이용해 주세요.")

    body = {
        "model": os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
        "voice": os.getenv("OPENAI_TTS_VOICE", "coral"),
        "input": text,
        "response_format": "mp3",
        "instructions": "Read the supplied text verbatim in warm, clear Korean. Pause briefly between cooking instructions.",
    }
    try:
        async with httpx.AsyncClient(timeout=22) as session:
            upstream = await session.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {key}"},
                json=body,
            )
            upstream.raise_for_status()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        try:
            payload = exc.response.json()
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            code = error.get("code") if isinstance(error, dict) else None
        except ValueError:
            code = None
        if code in ("insufficient_quota", "billing_hard_limit_reached"):
            reason = "openai_quota"
        else:
            reason = {
                401: "openai_authentication",
                403: "openai_permission",
                404: "openai_model_unavailable",
                429: "openai_rate_limit",
            }.get(status, "openai_request_failed")
        raise HTTPException(502, {"reason": reason, "upstream_status": status}) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, "AI 음성을 불러오지 못했어요.") from exc
    if not upstream.content or not upstream.headers.get("content-type", "").startswith("audio/"):
        raise HTTPException(502, "AI 음성 형식을 확인하지 못했어요.")
    return Response(upstream.content, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
