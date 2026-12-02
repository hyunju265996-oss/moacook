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
