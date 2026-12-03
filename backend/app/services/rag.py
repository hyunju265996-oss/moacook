"""RAG 프롬프트 조립. 현재 레시피·단계를 항상 근거에 포함한다."""
from ..models import Recipe


def build_context(recipe: Recipe | None, step_no: int | None, chunks: list[str]) -> str:
    parts = []
    if recipe:
        parts.append(f"[현재 레시피] {recipe.title}")
        if step_no:
            cur = next((s for s in recipe.steps if s.no == step_no), None)
            if cur:
                parts.append(f"[현재 단계 {cur.no}] {cur.body}")
    parts += [f"[근거 {i+1}] {c}" for i, c in enumerate(chunks)]
    return "\n".join(parts)


SYSTEM_RULES = (
    "문서(근거)에 없는 내용은 문서에서 가져온 것처럼 쓰지 않는다. "
    "질문에 바로 답하고, 확인된 재료 양은 숫자와 단위로 쓴다. "
    "알러지 정보는 검증된 데이터에 있을 때만 단정하고, 없으면 확인이 필요하다고 말한다."
)
