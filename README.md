# 모아쿡


## 구성 (2026-12-02 기준)
| 영역 | 위치 | 상태 |
|---|---|---|
| 챗봇 앱 프로토타입(A2UI 카드, RAG 출처 표시, 다이얼 타이머, 쿡이) | `app/index.html` | 동작. 사진은 제외 |
| 백엔드(FastAPI) | `backend/app` | 검색·재료 검색·상세는 실제 Supabase 연결 확인, 요리 세션·알러지 프로필은 메모리 |
| DB 스키마·RLS·검색 함수 | `backend/supabase` | Supabase에 적용 확인 |
| 식품안전나라 데이터 import | `backend/scripts/import_mafra.py` | 레시피 1,131개 import 확인 |
| 캐릭터 에셋 | `assets/cooki.png` | 쿡이 원본 이미지 (앱에는 이 이미지를 그대로 사용) |
| 설계 문서 | `docs/` | 개발 명세 포함 |

**아직 안 된 것:** 앱↔백엔드 연결(앱이 artifact라 외부 서버 호출 방법이 없음), 임베딩 RAG, 로그인, Spoonacular, 이미지 이용 조건 확인(이미지는 DB에는 있으나 앱에서 숨김).

## 앱 화면과 백엔드 연결해서 실행하기
```bash
cd backend
python3 -m uvicorn app.main:app --reload   # .env에 Supabase 키가 있어야 1,131개 DB가 연결돼요
# 브라우저에서 http://127.0.0.1:8000 열기
```
백엔드가 `app/index.html`을 같은 주소에서 열어 주기 때문에 화면이 `/api/...`를 바로 호출해요. 연결되면 상단에 "서버 연결됨" 띠가 뜨고, 내장 레시피에 없는 요리나 "두부 김치 있어" 같은 재료 질문을 서버 DB에서 찾아요. artifact나 파일로 열면 연결이 자동으로 꺼지고 내장 데이터로 동작해요.

## 웹에서 열기 (GitHub Pages)
`docs/index.html`이 웹용 앱이에요. 저장소 → Settings → Pages → Source를 `Deploy from a branch`, Branch를 `main`, 폴더를 `/docs`로 저장하면 `https://<아이디>.github.io/moacook/` 주소로 열려요.
웹 버전은 앱 안에 넣은 레시피로 동작하고, AI 답변과 서버 DB 검색은 백엔드·AI 키를 연결한 버전에서만 돼요. 제3자 요리 사진은 저작권 때문에 웹 배포본에서 뺐어요(해당 자리는 일러스트·안내로 대체).


## 사진 · 이용허락
- 식품안전나라 레시피 DB(data.go.kr/data/15060073)는 '이용허락범위 제한 없음'으로 확인했습니다. 이미지는 `recipe_images.license`에 기록하고 화면에 출처(식품의약품안전처 식품안전나라)를 표시합니다.
- 이미 적재한 데이터는 `backend/supabase/image_license.sql`을 Supabase SQL Editor에서 한 번 실행하세요.
- 대표 사진을 불러오지 못하면 같은 레시피의 단계 사진을 시도합니다. 사용할 수 있는 사진이 없으면 일러스트 없이 빈 사진 자리(사진 준비 중)만 보여 주고, 사진을 찾으면 바로 바뀝니다.
- GitHub Pages 버전(`docs/`)은 Render 서버(`moacook.onrender.com`)에 연결해 식품안전나라 사진을 가져옵니다. `app/index.html`을 고치면 `docs/index.html`과 `docs/voice/`에도 복사해야 웹에 반영됩니다.
- 내장 레시피·식품안전나라에 없는 메뉴는 서버 AI가 레시피를 만들고(`POST /api/recipes/generate`, 채팅에서도 자동), Supabase에 저장해 다음부터는 바로 보여 줍니다. 화면에는 'AI가 만든 레시피'로 표시합니다.
- Render 무료 서버는 15분 쉬면 잠들고, 깨어나는 데 30~60초 걸립니다. 그동안은 사진 자리가 비어 있고 챗봇 답변도 늦습니다.

## 웹 MVP
`docs/index.html` — 데스크톱에서는 실제 휴대폰 프레임 안에, 모바일에서는 전체 화면으로 열립니다.


## 배포해서 다른 사람도 쓰게 하기 (Render)
1. Render → New → **Blueprint** → 이 저장소 선택 (`render.yaml`을 읽어 서버를 만듭니다).
2. 환경변수를 Render 화면에서 직접 입력: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `LLM_API_KEY`, `MAFRA_API_KEY`, `AGRIFOOD_BASIC_KEY`·`AGRIFOOD_INGREDIENT_KEY`·`AGRIFOOD_STEP_KEY`(농식품 공공데이터포털 레시피 기본·재료·과정 API, 선택) (키는 채팅·GitHub에 올리지 않기).
3. 배포가 끝나면 `https://<서비스이름>.onrender.com` 주소로 접속 → 상단에 `서버 연결됨 · AI 답변 켜짐`이 보이면 정상.
4. `LLM_API_KEY`가 없거나 오류/한도 초과면 자동으로 DB 검색 기반 답변으로 대신합니다(앱이 멈추지 않음).
- 보호장치: IP당 분당 12회·하루 150회, 서비스 전체 하루 LLM 1,500회 상한 (`RATE_PER_MIN`, `RATE_PER_DAY`, `LLM_DAILY_CAP`로 조절).
- 무료 플랜은 15분 쓰지 않으면 잠들어 첫 접속이 30~60초 걸릴 수 있어요.

식품안전나라 실시간 조회는 Render 서비스의 `/health/food-safety`에서 확인할 수 있어요. `configured: true`는 키가 설정되었다는 뜻이고, `status: connected`는 COOKRCP01 레시피를 실제로 받아 왔다는 뜻이에요.
