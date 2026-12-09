from typing import Literal, Optional
from pydantic import BaseModel, Field

SourceType = Literal["own", "mafra", "agrifood", "spoonacular", "user"]


class Ingredient(BaseModel):
    name: str
    amount: float = Field(gt=0)          # 규칙 5-7: 숫자 필수
    unit: str
    group: str = "재료"
    estimated: bool = False             # '약간' 등을 기준표 숫자로 바꾼 경우 true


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
    category: Optional[str] = None      # 요리종류(국&찌개 등)
    method: Optional[str] = None        # 조리방법(끓이기 등)
    tip: Optional[str] = None
    cover_image: Optional[str] = None
    ai_generated: bool = False          # 공식 DB에 없어서 AI가 만든 레시피(검증 안 됨)


class Turn(BaseModel):
    role: Literal["user", "bot"]
    text: str = Field(max_length=400)


class CtxIng(BaseModel):
    name: str = Field(max_length=40)
    amount: float = 0
    unit: str = Field(default="", max_length=10)


class RecipeCtx(BaseModel):
    title: str = Field(max_length=60)
    ingredients: list[CtxIng] = Field(default_factory=list, max_length=40)
    steps: list[str] = Field(default_factory=list, max_length=25)


class ChatRequest(BaseModel):
    recipe: Optional[RecipeCtx] = None
    message: str = Field(min_length=1, max_length=300)
    history: list[Turn] = Field(default_factory=list, max_length=8)
    session_id: Optional[str] = None
    recipe_id: Optional[str] = None
    current_step: Optional[int] = None


class ProgressUpdate(BaseModel):
    current_step: int = Field(ge=1)


class Question(BaseModel):
    text: str


class AllergyList(BaseModel):
    allergens: list[str]
