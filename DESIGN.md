# 모아쿡 디자인 바꾸기

색·반경·폰트는 `design-tokens.json` 한 파일에서 관리해요. 피그마 파일의 변수(Color, Radius)와 이름이 같아요.

피그마 파일: https://www.figma.com/design/bq46OXPT4qHxpqvPrTP4fb

## 방법 1. 피그마에서 바꾸고 Claude에게 "피그마 변경 반영해줘"
Claude가 피그마 변수 값을 읽어 `design-tokens.json`을 고치고 앱에 적용해요.

## 방법 2. 직접 바꾸기
1. `design-tokens.json`의 값을 고쳐요. (예: `"blush": "#E5F0FA"`)
2. `python3 tools/apply_tokens.py` 를 실행해요. `app/`과 `docs/`에 반영돼요.
3. 포트폴리오 "직접 써보세요" 주소(projects 저장소)에도 반영하려면 `python3 tools/apply_tokens.py ../projects/moacook`
4. 커밋하고 푸시해요.

폰트는 `font.family`에 이름을 쓰고, 웹폰트가 필요하면 `googleFontsUrl`에 Google Fonts 주소를 넣어요.
