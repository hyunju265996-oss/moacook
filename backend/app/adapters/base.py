from typing import Protocol
from ..models import Recipe


class RecipeProvider(Protocol):
    name: str

    async def search(self, query: str, limit: int = 10) -> list[Recipe]: ...
