import {card} from './moacook.js';

export default {
  title: '모아쿡/카드',
  parameters: {layout: 'fullscreen'},
};

const act = {name: 'select_recipe', context: {recipeId: 'kbb'}};

export const 재료카드_쉬운계량 = {
  name: '재료 체크리스트 (쉬운 계량)',
  render: () => card('IngredientChecklist', {
    recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 2인분', version: '원본',
    groups: [{name: '재료', rows: [
      {name: '밥', amount: '2공기'}, {name: '김치', amount: '종이컵 1'}, {name: '대파', amount: '1대'},
      {name: '식용유', amount: '1큰술'}, {name: '고춧가루', amount: '1작은술'}, {name: '달걀', amount: '2개'},
    ]}],
  }),
};

export const 재료카드_바뀐재료 = {
  name: '재료 체크리스트 (바뀐·없는 재료 표시)',
  render: () => card('IngredientChecklist', {
    recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 2인분', version: '내 버전',
    groups: [{name: '재료', rows: [
      {name: '밥', amount: '2공기'}, {name: '김치', amount: '종이컵 1', miss: true},
      {name: '스팸', amount: '½캔', added: true}, {name: '달걀', amount: '2개'},
    ]}],
  }),
};

export const 단계카드 = {
  name: '단계 카드 (가이드 쿠킹)',
  render: () => card('StepCard', {
    recipeId: 'kbb', kind: 'step', stepNo: 2, total: 5, recipeName: '김치볶음밥', version: '원본',
    title: '김치 볶기', body: '팬에 식용유를 두르고 김치를 중불에서 2분 볶아요.', tip: '김치가 투명해질 때까지 볶으면 신맛이 줄어요.',
  }),
};

export const 레시피후보카드 = {
  name: '레시피 후보 카드',
  render: () => card('RecipePickCard', {recipeId: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 쉬움', action: act}),
};

export const 레시피한줄_재료중심추천 = {
  name: '레시피 한 줄 (냉장고 재료 추천)',
  render: () => card('RecipeRow', {
    recipeId: 'gjz', title: '계란찜', meta: '한식 · 15분 · 쉬움', badge: '재료 1/3', tone: 'neutral',
    note: '없는 재료: 새우젓, 대파', action: act,
  }),
};

export const 레시피한줄_알러지경고 = {
  name: '레시피 한 줄 (알러지 경고)',
  render: () => card('RecipeRow', {
    recipeId: 'mad', title: '마들렌', meta: '베이킹 · 40분', badge: '재료 6/6', tone: 'good',
    warn: '달걀·우유가 들어 있어요', action: act,
  }),
};

export const 칩 = {
  name: '키워드 칩',
  render: () => card('ChipRow', {chips: ['재료 더 알려줄래', '기념일 레시피 추천', '내 알러지 보기'].map(label => ({label, action: {name: 'send_text', context: {text: label}}}))}),
};

export const 진행률 = {
  name: '요리 진행률',
  render: () => card('CookingProgress', {stepNo: 3, total: 6}),
};

export const 인분선택 = {
  name: '인분 선택',
  render: () => card('PortionSelector', {current: 2, options: [1, 2, 3, 4]}),
};

export const 알림 = {
  name: '알림 (주의)',
  render: () => card('Notice', {text: '달걀 알러지가 있어서 계란찜은 뺐어요.', tone: 'warn'}),
};

export const 재료구하기 = {
  name: '재료 구하기',
  render: () => card('BuyCard', {title: '재료 구하기', items: [{name: '김치', amount: '150g'}, {name: '대파'}]}),
};
