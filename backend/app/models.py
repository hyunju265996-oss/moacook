from typing import Literal, Optional
from pydantic import BaseModel, Field

SourceType = Literal["own", "mafra", "spoonacular", "user"]


class Ingredient(BaseModel):
    name: str
    amount: float = Field(gt=0)          # 규칙 5-7: 숫자 필수
    unit: str
    group: str = "재료"


class Step(BaseModel):
    no: int
    body: str
    timer_seconds: Optional[int] = Field(default=None, gt=0)
    image_url: Optional[str] = None
    image_type: Optional[Literal["real_photo", "illustration"]] = None


class Recipe(BaseModel):
    id: str
    title: str
    source_type: SourceType
    cook_minutes: Optional[int] = None
    servings: Optional[int] = None
    ingredients: list[Ingredient] = []
    steps: list[Step] = []
    allergens: list[str] = []           # 코드 (egg, milk …)
    allergens_verified: bool = False
    license: Optional[str] = None


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    recipe_id: Optional[str] = None
    current_step: Optional[int] = None


class ProgressUpdate(BaseModel):
    current_step: int = Field(ge=1)


class Question(BaseModel):
    text: str


class AllergyList(BaseModel):
    allergens: list[str]
