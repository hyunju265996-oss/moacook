# 스토리북 실행과 배포

## 내 컴퓨터에서 보기

```bash
cd 프로젝트폴더/storybook   # package.json이 있는 폴더
npm install                  # 처음 한 번
npm run storybook            # http://localhost:6006 이 열려요
```

끄려면 터미널에서 `Ctrl + C`를 눌러요. 스토리 파일(`*.stories.js`)을 저장하면 화면이 바로 바뀌어요.

## 웹에 올리기 (Render 정적 사이트)

| 설정 | 값 |
| --- | --- |
| Root Directory | `storybook` |
| Build Command | `npm install && npm run build-storybook` |
| Publish Directory | `storybook-static` |

연결한 브랜치에 push하면 Render가 자동으로 다시 빌드해요.

## 안 될 때

| 증상 | 해결 |
| --- | --- |
| `npm error code ENOENT` | `package.json`을 못 찾은 거예요. Root Directory와 브랜치를 확인해요. |
| 포트가 이미 사용 중 | `npm run storybook -- -p 6007` |
| 모듈을 못 찾음 | `rm -rf node_modules` 후 `npm install` |
| 수정이 안 보임 | `Ctrl + C`로 끄고 다시 실행 |
