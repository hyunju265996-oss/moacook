import os, pathlib


def _load_env():
    for p in (pathlib.Path(".env"), pathlib.Path(__file__).resolve().parents[1] / ".env"):
        if p.exists():
            for line in p.read_text().splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))
            return


_load_env()
MAFRA_API_KEY = os.getenv("MAFRA_API_KEY", "").strip()
SPOONACULAR_API_KEY = os.getenv("SPOONACULAR_API_KEY", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
EXTERNAL_TIMEOUT = float(os.getenv("EXTERNAL_TIMEOUT", "4"))

# --- 서버 AI(LLM) ---
# LLM_PROVIDER: anthropic | openai (OpenAI 호환: Groq, OpenRouter 등). 키가 없으면 규칙 기반 답변으로 동작한다.
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic" if os.getenv("LLM_API_KEY", "").startswith("sk-ant") else "openai")
LLM_MODEL = os.getenv("LLM_MODEL", "claude-haiku-5-5" if LLM_PROVIDER == "anthropic" else "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
# 음성 대화는 속도가 우선이라 작고 빠른 모델을 따로 지정할 수 있다(비우면 LLM_MODEL).
LLM_VOICE_MODEL = os.getenv("LLM_VOICE_MODEL", "").strip()
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "20"))
# 사용량 보호: IP당 분/일 한도, 서비스 전체 하루 LLM 호출 상한(넘으면 규칙 기반으로 자동 전환)
RATE_PER_MIN = int(os.getenv("RATE_PER_MIN", "12"))
RATE_PER_DAY = int(os.getenv("RATE_PER_DAY", "150"))
LLM_DAILY_CAP = int(os.getenv("LLM_DAILY_CAP", "1500"))
