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
MAFRA_API_KEY = os.getenv("MAFRA_API_KEY", "")
SPOONACULAR_API_KEY = os.getenv("SPOONACULAR_API_KEY", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
EXTERNAL_TIMEOUT = float(os.getenv("EXTERNAL_TIMEOUT", "4"))
