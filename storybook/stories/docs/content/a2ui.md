# A2UI 소개

**A2UI는 에이전트(AI)가 화면을 그리는 방법이에요.** 에이전트는 화면 코드를 보내지 않고, "이 부품을 이 값으로 보여 줘"라는 JSON만 보내요. 앱은 **카탈로그에 등록된 부품**만 골라서 그려요.

## 흐름

1. **에이전트 → UI**: JSON 메시지를 보내요.
2. **앱**: 카탈로그에서 부품을 찾아 화면을 그려요. 카탈로그에 없는 부품은 그리지 않고 안내 문구만 보여 줘요.
3. **사용자 → 에이전트**: 카드를 누르거나 칩을 고르면 `action` 메시지가 에이전트로 돌아가요.

## 메시지 4가지

| 메시지 | 하는 일 |
| --- | --- |
| `createSurface` | 화면(surface) 하나를 만들고 카탈로그(`moacook/catalog/v1`)를 정해요. |
| `updateDataModel` | 화면에서 쓸 데이터를 넣거나 바꿔요. 부품 값에 `{"path": "/recipe/title"}`처럼 적으면 이 데이터를 가져와요. |
| `updateComponents` | 부품 목록을 보내요. `root`에서 시작해 `children`을 따라 내려가며 그려요. |
| `deleteSurface` | 화면을 지워요. |

사용자의 행동은 이런 모양으로 돌아가요.

```json
{"action": {"name": "select_recipe", "surfaceId": "s1", "context": {"recipeId": "kbb"}}}
```

실제로 눌러 보려면 **모아쿡 → A2UI** 스토리를 열어 보세요. 왼쪽에 메시지, 오른쪽에 그려진 화면이 나란히 있어요.

## 왜 카탈로그를 쓰나요

- **디자인이 깨지지 않아요.** 에이전트가 마음대로 화면을 만들 수 없어요.
- **안전해요.** 정해진 부품과 속성만 받아요.
- **같이 일하기 좋아요.** 디자이너는 부품과 사용 규칙을 정하고, 에이전트는 그 안에서 조합해요.

## 카탈로그 부품 (v1)

스토리 열은 이 스토리북에 화면이 있는지를 나타내요.

| 부품 | 쓰임 | 스토리 |
| --- | --- | --- |
| `Column` · `Row` | 세로·가로 배치 | ✓ |
| `RecipeGrid` | 레시피 카드 2열 | ✓ |
| `Text` | 말풍선·보조 문구 | ✓ |
| `Badge` | 상태 배지 | ✓ |
| `Button` | 행동 버튼 | ✓ |
| `ChipRow` | 키워드 칩 (최대 4개) | ✓ |
| `Notice` | 주의·팁·내가 추가한 내용 | ✓ |
| `DishImage` · `StepImage` | 완성 요리·단계 사진 | ✓ |
| `RecipePickCard` · `RecipeRow` | 레시피 후보 카드·한 줄 카드 | ✓ |
| `IngredientChecklist` | 재료 체크리스트 | ✓ |
| `StepCard` · `CookingProgress` | 가이드 쿠킹 단계·진행률 | ✓ |
| `PortionSelector` · `ScaleCard` | 인분 변경·변경 결과 | ✓ |
| `AnswerCard` · `SourceCard` · `ChangeTable` | RAG 답변·출처·변경 표 | ✓ |
| `FeedbackBar` | 도움 됐는지 묻기 | ✓ |
| `NutriCard` | 영양 카드 | ✓ |
| `CompleteCard` | 완성 사진 올리기 | ✓ |
| `BuyCard` | 재료 구하기 링크 | ✓ |
| `ReviewSummary` | 후기 요약 | ✓ |
| `ReviewList` · `CookingTimer` · `FridgeBox` · `HistoryCard` · `AllergyCard` · `SituationCard` · `CommunityCard` | 앱의 저장된 정보나 서버와 연결되는 부품 | 앱에서 확인 |

참고: 현재 앱은 `AnswerCard`를 그릴 때 근거 단계 배지(문서 근거·근거 없음)와 출처 카드를 화면에 내지 않아요(`app/index.html`에서 `AnswerCard`의 그리기 방식을 덮어쓰고 있어요). 출처 카드(`SourceCard`)만 따로 보내면 그려져요.

마지막 줄의 부품은 사용자의 기록·알러지·냉장고 재료·서버 데이터를 읽어서 그려요. 스토리북은 앱과 분리된 화면이라, 실제 앱에서 확인해요.

자세한 규칙은 **문서 → AI 규칙** 페이지에 있어요.
