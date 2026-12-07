// QA 체크리스트용 "상태" 스토리 모음
// 기본 상태는 Cards.stories.js에 있고, 여기에는 검수할 때 꼭 열어 봐야 하는 상태만 모았다.
//   ① 버튼: 기본 · 비활성 · 처리 중      ② 긴 문구(잘림 확인)      ③ 빈 결과 · 실패(복구)
//   ④ 좁은 화면(320px)                  ⑤ 다국어(영어)            ⑥ 키보드(Tab · Enter)
import {expect, userEvent, within} from 'storybook/test';
import {card} from './moacook.js';

export default {
  title: '모아쿡/상태 검수',
  parameters: {layout: 'fullscreen'},
};

const act = {name: 'select_recipe', context: {recipeId: 'kbb'}};
const retry = {name: 'send_text', context: {text: '다시 추천해줘'}};

/** 카드 여러 개를 세로로 쌓아 한 스토리에서 나란히 비교한다. */
function stack(...boxes) {
  const wrap = document.createElement('div');
  wrap.append(...boxes);
  return wrap;
}

// ── ① 버튼 상태 ─────────────────────────────────────────────
export const 버튼_기본_비활성_처리중 = {
  name: '① 버튼 (기본 · 비활성 · 처리 중)',
  render: () => stack(
    card('Button', {label: '이 레시피로 시작', action: act}),
    card('Button', {label: '이 레시피로 시작', disabled: true, action: act}),
    card('Button', {label: '추천 받는 중…', disabled: true, action: act}),
    card('Button', {label: '이전', variant: 'outline', small: true, action: act}),
  ),
  play: async ({canvasElement}) => {
    const c = within(canvasElement);
    const buttons = await c.findAllByRole('button');
    // 기본 1개는 눌러지고, 비활성 2개는 눌러지지 않아야 한다.
    await expect(buttons[0]).toBeEnabled();
    await expect(buttons[1]).toBeDisabled();
    await expect(buttons[2]).toBeDisabled();
  },
};

// ── ② 긴 문구 ──────────────────────────────────────────────
const LONG = '매콤달콤 숙성 묵은지와 두툼한 스팸을 듬뿍 넣고 센 불에 볶아 낸 특별한 김치볶음밥';

export const 긴문구_재료카드 = {
  name: '② 긴 문구 — 재료 체크리스트',
  render: () => card('IngredientChecklist', {
    recipeId: 'kbb', title: LONG, meta: '한식 · 15분 · 2인분 · 매콤한 맛 · 아이와 함께 · 냉장고 털이', version: '내 버전',
    groups: [{name: '재료', rows: [
      {name: '3주 이상 숙성시킨 국산 배추 묵은지(신 김치)', amount: '종이컵으로 1컵 반'},
      {name: '스팸', amount: '½캔', added: true},
      {name: '굵은 고춧가루(없으면 고운 것도 가능)', amount: '1작은술', miss: true},
    ]}],
  }),
};

export const 긴문구_후보카드 = {
  name: '② 긴 문구 — 레시피 후보 카드',
  render: () => card('RecipePickCard', {recipeId: 'kbb', title: LONG, meta: '한식 · 15분 · 쉬움 · 냉장고 재료로 바로 가능', action: act}),
};

export const 긴문구_한줄카드 = {
  name: '② 긴 문구 — 레시피 한 줄 (이름·메모·경고)',
  render: () => card('RecipeRow', {
    recipeId: 'mad', title: '레몬 제스트를 듬뿍 넣은 프랑스식 버터 마들렌', meta: '베이킹 · 40분 · 반죽 휴지 포함', badge: '재료 6/6', tone: 'good',
    warn: '달걀·우유·밀가루(글루텐)·버터가 들어 있어요', note: '없는 재료: 레몬, 설탕, 베이킹파우더, 바닐라 익스트랙', action: act,
  }),
};

// ── ③ 빈 결과 · 실패(복구) ──────────────────────────────────
export const 빈결과 = {
  name: '③ 빈 결과 (조건에 맞는 레시피 없음)',
  render: () => stack(
    card('Notice', {text: '알러지(달걀·우유)와 빼고 싶은 재료를 모두 반영하니 맞는 레시피가 없어요.', tone: 'tip'}),
    card('ChipRow', {chips: ['빼는 재료 줄이기', '다른 재료로 찾기'].map(label => ({label, action: {name: 'send_text', context: {text: label}}}))}),
  ),
};

export const 재료없음 = {
  name: '③ 빈 상태 (재료가 하나도 없음)',
  render: () => card('IngredientChecklist', {
    recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 2인분', version: '내 버전', groups: [],
  }),
};

export const 추천실패_다시시도 = {
  name: '③ 실패 → 재시도 (다음 행동 안내)',
  render: () => stack(
    card('Notice', {text: '지금은 추천을 불러오지 못했어요. 입력한 재료는 그대로 남아 있어요.', tone: 'warn'}),
    card('Button', {label: '다시 추천받기', action: retry}),
    card('ChipRow', {chips: [{label: '재료 그대로 두고 레시피 직접 고르기', action: {name: 'send_text', context: {text: '레시피 목록 보여줘'}}}]}),
  ),
};

// ── ④ 좁은 화면 ────────────────────────────────────────────
export const 좁은화면_320 = {
  name: '④ 좁은 화면 320px (긴 문구 + 칩 + 인분 선택)',
  render: () => stack(
    card('RecipeRow', {recipeId: 'mad', title: '레몬 제스트를 듬뿍 넣은 프랑스식 버터 마들렌', meta: '베이킹 · 40분', badge: '재료 6/6', tone: 'good', warn: '달걀·우유가 들어 있어요', action: act}, {width: 320}),
    card('PortionSelector', {current: 2, options: [1, 2, 3, 4, 5, 6]}, {width: 320}),
    card('ChipRow', {chips: ['재료 더 알려줄래', '기념일 레시피 추천', '내 알러지 보기', '냉장고 재료로 추천'].map(label => ({label, action: {name: 'send_text', context: {text: label}}}))}, {width: 320}),
  ),
};

// ── ⑤ 다국어 ──────────────────────────────────────────────
export const 다국어_영어 = {
  name: '⑤ 다국어 (영어 문구)',
  render: () => card('IngredientChecklist', {
    recipeId: 'kbb', title: 'Kimchi Fried Rice with Crispy Fried Egg', meta: 'Korean · 15 min · serves 2', version: '원본',
    groups: [{name: 'Ingredients', rows: [
      {name: 'Cooked short-grain rice', amount: '2 bowls'}, {name: 'Aged kimchi, chopped', amount: '1 cup'},
      {name: 'Gochugaru (Korean chili flakes)', amount: '1 tsp'},
    ]}],
  }),
};

// ── ⑥ 키보드 ──────────────────────────────────────────────
export const 키보드_후보카드 = {
  name: '⑥ 키보드 (Tab으로 이동 · Enter로 선택)',
  render: () => stack(
    card('RecipePickCard', {recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 쉬움', action: act}),
    card('Button', {label: '다음', action: act}),
  ),
  play: async ({canvasElement}) => {
    const c = within(canvasElement);
    const pick = await c.findByRole('button', {name: '김치볶음밥'});
    await userEvent.tab();
    await expect(pick).toHaveFocus();            // 첫 Tab에 후보 카드로 포커스가 온다
    await userEvent.keyboard('{Enter}');         // Enter로 선택해도 오류가 나지 않는다
    await userEvent.tab();
    await expect(await c.findByRole('button', {name: '다음'})).toHaveFocus(); // 다음 Tab은 아래 버튼
  },
};
