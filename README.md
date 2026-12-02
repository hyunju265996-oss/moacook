# 모아쿡


## 구성 (2026-12-02 기준)
| 영역 | 위치 | 상태 |
|---|---|---|
| 챗봇 앱 프로토타입(A2UI 카드, RAG 출처 표시, 다이얼 타이머, 쿡이) | `app/index.html` | 동작. 사진은 제외 |
| 백엔드(FastAPI) | `backend/app` | 검색·재료 검색·상세는 실제 Supabase 연결 확인, 요리 세션·알러지 프로필은 메모리 |
| DB 스키마·RLS·검색 함수 | `backend/supabase` | Supabase에 적용 확인 |
| 식품안전나라 데이터 import | `backend/scripts/import_mafra.py` | 레시피 1,131개 import 확인 |
| 캐릭터 에셋 | `assets/cooki-*.svg` | 표정 5종 |
| 설계 문서 | `docs/` | 개발 명세 포함 |

**아직 안 된 것:** 앱↔백엔드 연결(앱이 artifact라 외부 서버 호출 방법이 없음), 임베딩 RAG, 로그인, Spoonacular, 이미지 이용 조건 확인(이미지는 DB에는 있으나 앱에서 숨김).
