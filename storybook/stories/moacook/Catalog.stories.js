// A2UI 카탈로그에 있는 나머지 부품들 (Cards.stories.js에 없던 것)
// 카탈로그 = 디자이너가 정한 "에이전트가 쓸 수 있는 부품 목록"이고, 여기 없는 부품은 앱이 그리지 않는다.
import {card, surface} from './moacook.js';

export default {
  title: '모아쿡/카탈로그',
  parameters: {layout: 'fullscreen'},
};

const act = {name: 'select_recipe', context: {recipeId: 'kbb'}};

// ── 기본 부품 ──────────────────────────────────────────────
export const 배지_4가지 = {
  name: '배지 (neutral · primary · good · error)',
  render: () => surface([
    {id: 'root', component: 'Row', wrap: true, children: ['a', 'b', 'c', 'd']},
    {id: 'a', component: 'Badge', text: '기본', tone: 'neutral'},
    {id: 'b', component: 'Badge', text: 'AI 답변', tone: 'primary'},
    {id: 'c', component: 'Badge', text: '문서 근거', tone: 'good'},
    {id: 'd', component: 'Badge', text: '근거 없음', tone: 'error'},
  ]),
};

export const 텍스트_말풍선과_보조문구 = {
  name: '텍스트 (말풍선 · 보조 문구)',
  render: () => surface([
    {id: 'root', component: 'Column', children: ['b', 'm']},
    {id: 'b', component: 'Text', variant: 'bubble', text: '김치볶음밥 레시피를 찾아 왔어요.'},
    {id: 'm', component: 'Text', variant: 'meta', text: '한식 · 15분 · 2인분'},
  ]),
};

export const 알림_네_가지_톤 = {
  name: '알림 (warn · tip · mine · ok)',
  render: () => surface([
    {id: 'root', component: 'Column', children: ['w', 't', 'm', 'o']},
    {id: 'w', component: 'Notice', tone: 'warn', text: '달걀 알러지가 있어서 계란찜은 뺐어요.'},
    {id: 't', component: 'Notice', tone: 'tip', text: '없는 재료: 대파, 새우젓'},
    {id: 'm', component: 'Notice', tone: 'mine', text: '내가 추가한 내용: 참기름 1작은술'},
    {id: 'o', component: 'Notice', tone: 'ok', text: '레시피에 반영했어요.'},
  ]),
};

export const 버튼_두_가지_모양 = {
  name: '버튼 (채움 · 윤곽 · 작은 크기)',
  render: () => surface([
    {id: 'root', component: 'Row', children: ['a', 'b', 'c']},
    {id: 'a', component: 'Button', label: '시작하기', action: act},
    {id: 'b', component: 'Button', label: '이전', variant: 'outline', small: true, action: act},
    {id: 'c', component: 'Button', label: '다음', small: true, action: act},
  ]),
};

// ── 배치 ──────────────────────────────────────────────────
export const 레시피_그리드 = {
  name: '레시피 그리드 (2열)',
  render: () => surface([
    {id: 'root', component: 'RecipeGrid', children: ['a', 'b', 'c', 'd']},
    {id: 'a', component: 'RecipePickCard', recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 쉬움', action: act},
    {id: 'b', component: 'RecipePickCard', recipeId: 'gjz', title: '계란찜', meta: '한식 · 15분 · 쉬움', action: act},
    {id: 'c', component: 'RecipePickCard', recipeId: 'mad', title: '마들렌', meta: '베이킹 · 40분', action: act},
    {id: 'd', component: 'RecipePickCard', recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 쉬움', action: act},
  ]),
};

// ── 근거 · 답변 ───────────────────────────────────────────
export const 출처_카드 = {
  name: '출처 카드',
  render: () => card('SourceCard', {label: '레시피 문서 · 김치볶음밥 2단계', quote: '김치를 중불에서 2분 볶는다', level: '높음'}),
};

export const 변경_전후_표 = {
  name: '변경 전 → 후 표',
  render: () => card('ChangeTable', {rows: [['김치', '150g', '200g'], ['식용유', '1큰술', '2큰술']]}),
};

export const 답변_카드 = {
  name: '답변 카드 (답변 + 변경 표 + 주의 + 다음 행동)',
  render: () => card('AnswerCard', {
    answer: '김치는 중불에서 2분 정도 먼저 볶아 주세요.',
    table: [['김치', '150g', '200g']],
    warn: '김치가 타지 않게 중간에 저어 주세요.',
    pending: {label: '이 단계로 이동', action: {name: 'go_step', context: {stepNo: 2}}},
  }),
};

export const 피드백_세_상태 = {
  name: '피드백 (묻는 중 · 좋아요 · 아쉬워요)',
  render: () => surface([
    {id: 'root', component: 'Column', children: ['a', 'b', 'c']},
    {id: 'a', component: 'FeedbackBar'},
    {id: 'b', component: 'FeedbackBar', value: 'up'},
    {id: 'c', component: 'FeedbackBar', value: 'down'},
  ]),
};

// ── 요리 기록 · 영양 · 인분 ────────────────────────────────
export const 영양_카드 = {
  name: '영양 카드',
  render: () => card('NutriCard', {
    title: '김치볶음밥', per: {k: 520, c: 75, p: 14, f: 18}, servings: '2인분',
    rows: [['식용유', 120], ['밥', 300]], missing: ['소금'],
  }),
};

export const 인분_변경_결과 = {
  name: '인분 변경 결과 (단계별 계량)',
  render: () => card('ScaleCard', {
    title: '4인분으로 바꿨어요', sub: '재료 양을 다시 계산했어요 (×2)',
    rows: [
      {no: 1, t: '재료 손질', items: ['김치 300g', '대파 2대']},
      {no: 2, t: '볶기', items: ['식용유 2큰술', '밥 4공기']},
      {no: 3, t: '마무리', items: []},
    ],
    note: '간은 마지막에 맞춰 주세요.',
  }),
};

export const 완성_카드 = {
  name: '완성 카드 (사진 올리기)',
  render: () => card('CompleteCard', {recipeId: 'kbb', title: '김치볶음밥'}),
};

// ── 사진 · 후기 ───────────────────────────────────────────
export const 요리_사진 = {
  name: '요리 사진 (등록 버튼 있음 / 없음)',
  render: () => surface([
    {id: 'root', component: 'Column', children: ['a', 'b']},
    {id: 'a', component: 'DishImage', recipeId: 'kbb', editable: true},
    {id: 'b', component: 'DishImage', recipeId: 'kbb'},
  ]),
};

export const 단계_사진 = {
  name: '단계 사진',
  render: () => card('StepImage', {recipeId: 'kbb', stepNo: 2, recipeName: '김치볶음밥'}),
};

export const 후기_요약 = {
  name: '후기 요약',
  render: () => card('ReviewSummary', {recipeId: 'kbb'}),
};
