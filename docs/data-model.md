# 모아쿡 데이터 구조 v0.1

`data/`의 파일은 현재 앱의 레시피 32개에서 **스크립트로 추출**한 것이다. (`is_sample: true` = 앱에 들어 있는 예시 레시피)

## 1. 관계도
```
users ──< my_recipes ──< recipe_versions   (바꾼 내용 기록)
  ├──< allergies
  ├──< reviews >── recipes ──< recipe_steps
  ├──< posts ──< comments        recipes ──< recipe_ingredients >── ingredients
  └──< chat_sessions ──< chat_messages    recipes ──< recipe_tags
                                           recipes ──< chunks  (RAG 검색 단위)
```

## 2. 현재 파일 (`data/`)
| 파일 | 건수 | 내용 |
|---|---|---|
| `recipes.json` | 32 | 레시피(재료 참조, 단계, 시간·난이도·인분) |
| `ingredients.json` | 94 | 재료 사전 (이름, 동의어, 알러지 그룹) |
| `chunks.json` | 251 | RAG 검색 조각 (재료 1 + 단계별 + 정보 1 / 레시피, FAQ 45) |
| `allergen_groups.json` | — | 알러지 그룹 → 해당 재료 단어 |

## 3. 테이블 정의

### recipes
`id, title, category, time_min, difficulty, servings, serving_unit, keywords[], source(official|mine|community), is_sample, photo_url, ingredients[], steps[]`

### ingredients
`id, name, aliases[], allergens[]` — 동의어(달걀/계란)와 알러지 그룹(우유·달걀·밀·견과류 등)을 여기서 관리한다.

### recipe_ingredients (recipes.json 안에 포함)
`ingredient_id, group(반죽·소스 등), amount, unit` — 단위는 g, ml, 개, 큰술 등이고 "약간"은 amount 0.

### recipe_steps (recipes.json 안에 포함)
`order, title, text, type(chop|heat|mix|chill|bake|plate…), tip`

### chunks (RAG)
| 필드 | 설명 |
|---|---|
| `chunk_id` | `hwi#step3`, `hwi#ing`, `hwi#info`, `faq#12` |
| `recipe_id` | 출처 레시피 (FAQ는 null) |
| `type` | ingredients / step / info / faq |
| `text` | 검색·인용에 쓰는 문장 |
| `keywords[]` | 검색 보조어 |
| `meta` | 단계 번호 등 |

**쪼개는 원칙**: 출처 카드에 "레시피 · n단계"처럼 정확히 표시할 수 있도록 단계마다 1조각, 재료 1조각.
**검색 방식(현재)**: 2글자 단위 + 희소 단어 가중치(idf), 동의어 정규화(계란→달걀), 조사 제거. 점수가 기준 미만이면 "근거 없음/일반 정보"로 넘어간다.
**다음 단계**: 의미 기반 검색(임베딩)과 사진·후기 chunk 추가.

### 아직 파일이 없는 것 (저장 연결 때 만든다)
| 테이블 | 필드 |
|---|---|
| my_recipes / recipe_versions | `id, user_id, recipe_id, change_text(말한 그대로), diff, created_at` |
| allergies | `user_id, group` |
| reviews / posts / comments | `id, recipe_id, user_id, text, photo_id, is_sample, created_at` |
| chat_messages | `session_id, role, text, tier, sources[], created_at` |

## 4. 저장 위치 (연결 방식 A)
| 데이터 | 저장 | 비고 |
|---|---|---|
| 레시피(공식) | 앱 코드에 포함 → 다음에는 db | 읽기 전용 |
| 내 레시피·버전·알러지 | `db` 개인 공간 | 본인만 읽음 |
| 후기·글·댓글 | `db` 공유 공간 | 작성자만 수정, 예시는 `is_sample` |
| 사진 | `assets` 업로드 → `db`에 id만 저장 | 가로 800px 이하 JPEG |
| 챗봇 답변 | `sample`(앱에서 Claude 호출) | 참고자료 안에서만 답하도록 프롬프트 |

현재(오늘 아침 기준)는 모두 브라우저 `localStorage`에 있어 다른 기기에서 보이지 않는다.

## 5. 이미지 규칙
- 경로: `recipes/{id}/main.jpg`, 단계 사진 `recipes/{id}/step{n}.jpg`
- 가로 800px 이하 JPEG, 대체 텍스트 "레시피 이름 + 완성 모습"
- 직접 찍은 사진만 사용, 타 사이트 사진·레시피 복사 금지
