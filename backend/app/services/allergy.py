"""재료 이름으로 알러지를 '추정'한다(확인 전: verified=false)."""
import re

ALLERGENS = {  # code: (한글명, 재료 키워드)
    "egg": ("난류", r"달걀|계란|메추리알"),
    "milk": ("우유", r"우유|치즈|버터|생크림|요거트|요구르트|크림"),
    "wheat": ("밀", r"밀가루|국수|소면|파스타|빵|부침가루|튀김가루|만두피|우동"),
    "soy": ("대두", r"두부|두유|콩|된장|간장|고추장"),
    "peanut": ("땅콩", r"땅콩"),
    "shellfish": ("갑각류", r"새우|게|꽃게|랍스터"),
    "fish": ("생선", r"멸치|참치|연어|고등어|명태|동태|조기|갈치|다시마육수|멸치육수"),
    "sesame": ("참깨", r"참깨|깨소금|참기름|통깨"),
    "pork": ("돼지고기", r"돼지|삼겹|베이컨|햄"),
    "beef": ("쇠고기", r"쇠고기|소고기|양지"),
    "chicken": ("닭고기", r"닭"),
}


def guess_allergens(names: list[str]) -> set[str]:
    text = " ".join(names)
    return {code for code, (_, pat) in ALLERGENS.items() if re.search(pat, text)}
