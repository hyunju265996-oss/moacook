# 모아쿡 개발 명세 (GPT 정리본 기반)

> 상태 표기: ✅ 앱에 구현·테스트됨 / 🟡 스캐폴드만 있음(실서비스 미검증) / ⬜ 아직 없음

## 1. 레시피 제공 방식 — 하이브리드 (자체 DB + 외부 API)
1. 자체 DB(`recipes` 계열)에서 먼저 검색한다.
2. 결과가 부족하면 한식은 농림축산식품 공공데이터, 해외 레시피는 Spoonacular에서 보충한다.
3. 제목 기준으로 중복을 제거하고 자체 DB를 우선한다.
4. 사용자 알러지 재료가 있는 레시피는 제외하고, 알러지 정보가 검증되지 않은 레시피는 "확인 필요"로 표시한다. AI가 알러지를 추정해 단정하지 않는다.
5. 외부 API가 실패하면 자체 DB 결과만으로 응답한다.
구현: `backend/app/services/recipes.py` 🟡 (단위 테스트 통과, 실제 외부 호출 미검증)

## 2. 외부 API 연결 계획
| 대상 | 용도 | 상태 |
|---|---|---|
| 식품안전나라 COOKRCP01 | 한식 레시피·재료 | 🟡 `adapters/mafra.py` — 실제 응답 필드 확인(2026-12-02, 캡처 기준), 재료·단계 파서와 테스트 통과. 오류 응답·한도·이미지 이용 조건은 미확인 |
| Spoonacular | 해외 레시피 | 🟡 `adapters/spoonacular.py` — 공식 문서 기준 작성, 호출 미검증 |
키는 서버 환경변수로만 읽고 앱(HTML)에는 넣지 않는다. 이미지는 `image_type`(real_photo/illustration)과 라이선스를 저장하고, 라이선스 미확인 이미지는 숨긴다.

## 3. DB 설계 (Supabase PostgreSQL)
`backend/supabase/schema.sql` 🟡 — recipes, recipe_ingredients(amount>0 제약), recipe_steps(timer_seconds), recipe_images, recipe_sources, allergens, recipe_allergens(verified), profiles, user_allergies, saved_recipes, cooking_sessions, cooking_history, chat_messages, recipe_chunks(pgvector). 개인 데이터 테이블은 RLS로 본인만 접근.

## 4. RAG
- 검색 대상: 레시피 개요·재료·단계·팁을 청크로 나눠 임베딩(`recipe_chunks`).
- 질문 시 **현재 레시피와 현재 단계**를 항상 근거에 포함한다 (`services/rag.py` ✅ 테스트).
- 근거가 없으면 모른다고 답하고 출처 카드와 "문서에 근거한 답인지"를 표시 (앱 ✅).
- 임베딩 검색·LLM 호출 🟡 자리표시자.

## 5. A2UI 카탈로그 매핑
| 명세 컴포넌트 | 앱 구현 |
|---|---|
| RecipeCard | RecipeCard ✅ |
| IngredientChecklist | IngredientCard(체크) ✅ |
| StepPhoto | 단계 카드의 "사진으로 자세히 보기" ✅ (일러스트는 배지 표시) |
| CookingTimer | CookingTimer(다이얼) ✅ |
| SubstitutionCard | 대체 재료 안내(SUBS) ✅ |
| AllergyWarning | AllergyCard ✅ |
| PortionSelector | PortionSelector ✅ |
| CompletionCard | 완료 카드 ✅ |
| CookingProgress | CookingProgress ✅ |

## 6. 화면
채팅 홈(4개 키워드 칩) → 레시피 카드 → 시작하기 → 실전 모드 단계 카드(사진, 타이머, 진행 바) → 완료. 하단 탭은 챗봇·레시피북·규칙. 쿡이 표정 5종(기본·집중·성공·실패·졸림) ✅.
색: 크림 #FFF8EF, 밀크티 #E9BFA0, 토마토 #D96B3B, 세이지 #789B76, 코코아 #49372E. 토마토색은 흰 배경 글자 대비가 AA에 못 미쳐 강조 도형에만 쓰고 글자에는 더 진한 #C2531B를 쓴다.

## 7. API 엔드포인트
`/api/chat`, `GET /api/recipes/search`, `/api/recipes/{id}`, `/steps`, `/images`, `POST /save`, `POST /api/cooking/start`, `PATCH /api/cooking/{sid}/progress`, `POST /question`, `POST /complete`, `GET·PUT /api/profile/allergies`, `GET /api/profile/history` — 모두 `backend/app/routers`에 뼈대 🟡 (인증·DB 연결 전, 세션은 메모리).

## 8. 보안
키는 백엔드 환경변수, RLS, 알러지는 민감 정보, 이미지 출처·라이선스 확인, AI가 검증 안 된 알러지 정보를 만들지 않음, 외부 API 실패 시 자체 DB 대체. (`.env.example`, `.gitignore`, 테스트로 일부 확인)

## 9. 단계별 계획
1. 자체 DB 시드 import → 2. Supabase 스키마 적용·RLS 검증 → 3. 검색 API + 앱 연결 → 4. 외부 API 어댑터 검증 → 5. 임베딩·RAG·LLM 연결 → 6. 인증, 알러지 프로필, 이력.

## 10. 완료 체크리스트 (현재)
- [x] 챗봇 홈, 4개 키워드 칩
- [x] A2UI 카드 카탈로그
- [x] 시작하기 → 단계 카드 흐름, 진행 바
- [x] 다이얼 타이머와 알람 (앱을 열어 둔 동안만)
- [x] 재료 양 숫자 표기
- [x] 출처 카드, 근거 표시, AI 규칙 화면
- [x] 알러지 카드, 나만의 레시피 만들기
- [x] 쿡이 표정, 팔레트
- [x] 백엔드 뼈대와 단위 테스트(6개 통과)
- [x] Supabase 적용, 식품안전나라 레시피 1,131개 import(2026-12-02, 재료·단계·이미지 주소·알러지 추정 포함)
- [x] 식품안전나라 실호출 검증
- [ ] Spoonacular 실호출 검증 (키 필요)
- [ ] 임베딩 검색·LLM 연결, 인증

## 11. 프로젝트 구조
```
app/index.html        프로토타입(사진 제외)
data/                 레시피·청크 JSON
backend/app/          FastAPI (routers, adapters, services)
backend/supabase/     schema.sql
backend/tests/        단위 테스트
docs/                 설계 문서
```
