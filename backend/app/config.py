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
# 농림축산식품 공공데이터포털 레시피 API: API마다 키가 다르면 3개를, 같으면 AGRIFOOD_API_KEY 하나만 넣는다
AGRIFOOD_API_KEY = os.getenv("AGRIFOOD_API_KEY", "").strip()
AGRIFOOD_BASIC_KEY = os.getenv("AGRIFOOD_BASIC_KEY", "").strip() or AGRIFOOD_API_KEY      # 레시피 기본정보
AGRIFOOD_INGREDIENT_KEY = os.getenv("AGRIFOOD_INGREDIENT_KEY", "").strip() or AGRIFOOD_API_KEY  # 레시피 재료정보
AGRIFOOD_STEP_KEY = os.getenv("AGRIFOOD_STEP_KEY", "").strip() or AGRIFOOD_API_KEY        # 레시피 과정정보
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
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "20"))
# 사용량 보호: IP당 분/일 한도, 서비스 전체 하루 LLM 호출 상한(넘으면 규칙 기반으로 자동 전환)
RATE_PER_MIN = int(os.getenv("RATE_PER_MIN", "12"))
RATE_PER_DAY = int(os.getenv("RATE_PER_DAY", "150"))
LLM_DAILY_CAP = int(os.getenv("LLM_DAILY_CAP", "1500"))
