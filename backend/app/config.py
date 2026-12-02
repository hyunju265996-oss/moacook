import os

MAFRA_API_KEY = os.getenv("MAFRA_API_KEY", "")
SPOONACULAR_API_KEY = os.getenv("SPOONACULAR_API_KEY", "")
EXTERNAL_TIMEOUT = float(os.getenv("EXTERNAL_TIMEOUT", "4"))
