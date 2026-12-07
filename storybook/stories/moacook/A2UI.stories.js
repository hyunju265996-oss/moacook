// A2UI: 에이전트가 JSON 메시지를 보내면, 앱이 "카탈로그에 있는 부품"으로만 화면을 그린다.
// 아래 스토리는 그 메시지(왼쪽)와 그려진 화면(오른쪽)을 나란히 보여 준다.
import {surface} from './moacook.js';

export default {
  title: '모아쿡/A2UI',
  parameters: {layout: 'fullscreen'},
};

const CATALOG_ID = 'moacook/catalog/v1';

/** 메시지 JSON과 그려진 화면을 한 줄에 나란히 놓는다. 화면의 카드를 누르면 "UI → 에이전트" 메시지가 아래에 찍힌다. */
function demo({title, note, components, data}) {
  const messages = [{createSurface: {surfaceId: 's1', catalogId: CATALOG_ID}}];
  if (data) messages.push({updateDataModel: {surfaceId: 's1', path: '/', value: data}});
  messages.push({updateComponents: {surfaceId: 's1', components}});

  const wrap = document.createElement('div');
  wrap.style.cssText = 'font-family:system-ui,sans-serif;padding:16px;width:min(1100px,100%);box-sizing:border-box;margin:0 auto';
  const head = document.createElement('h3');
  head.textContent = title;
  head.style.cssText = 'margin:0 0 4px';
  const sub = document.createElement('p');
  sub.textContent = note;
  sub.style.cssText = 'margin:0 0 12px;color:#66575C;font-size:14px';

  const grid = document.createElement('div');
  grid.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px;align-items:start';

  const left = document.createElement('div');
  const lh = document.createElement('b');
  lh.textContent = '에이전트 → UI (보내는 메시지)';
  const pre = document.createElement('pre');
  pre.textContent = JSON.stringify(messages, null, 2);
  pre.style.cssText = 'background:#352B30;color:#FFFBF8;padding:12px;border-radius:12px;font-size:12px;overflow:auto;max-height:480px;margin:8px 0 0';
  left.append(lh, pre);

  const right = document.createElement('div');
  const rh = document.createElement('b');
  rh.textContent = '앱이 그린 화면';
  const out = document.createElement('pre');
  out.textContent = '카드를 눌러 보세요. 사용자의 행동이 여기에 JSON으로 나와요.';
  out.style.cssText = 'background:#EEE6DB;color:#352B30;padding:12px;border-radius:12px;font-size:12px;overflow:auto;margin:8px 0 0;white-space:pre-wrap';
  const onAction = a => {
    out.textContent = '사용자 → 에이전트\n' + JSON.stringify({action: {name: a.name, surfaceId: 's1', context: a.context || {}}}, null, 2);
  };
  right.append(rh, surface(components, data || {}, {onAction}), out);

  grid.append(left, right);
  wrap.append(head, sub, grid);
  return wrap;
}

export const 메시지에서_화면으로 = {
  name: '메시지 → 화면 (레시피 추천)',
  render: () => demo({
    title: '에이전트가 보낸 JSON이 화면이 돼요',
    note: '화면 전체는 root 부품에서 시작해 children 목록을 따라 내려가며 그려져요.',
    components: [
      {id: 'root', component: 'Column', children: ['say', 'r1', 'r2', 'chips']},
      {id: 'say', component: 'Text', variant: 'bubble', text: '냉장고 재료로 만들 수 있는 요리를 골라 봤어요.'},
      {id: 'r1', component: 'RecipeRow', recipeId: 'gjz', title: '계란찜', meta: '한식 · 15분 · 쉬움', badge: '재료 1/3', tone: 'neutral', note: '없는 재료: 새우젓, 대파', action: {name: 'select_recipe', context: {recipeId: 'gjz'}}},
      {id: 'r2', component: 'RecipeRow', recipeId: 'mad', title: '마들렌', meta: '베이킹 · 40분', badge: '재료 6/6', tone: 'good', warn: '달걀·우유가 들어 있어요', action: {name: 'select_recipe', context: {recipeId: 'mad'}}},
      {id: 'chips', component: 'ChipRow', chips: [{label: '재료 더 알려줄래', action: {name: 'send_text', context: {text: '재료 더 알려줄래'}}}]},
    ],
  }),
};

export const 데이터_연결 = {
  name: '데이터 연결 (updateDataModel)',
  render: () => demo({
    title: '화면 구조와 데이터를 따로 보내요',
    note: '부품의 값에 {"path": "/recipe/title"}처럼 적으면 데이터 모델에서 값을 가져와 채워요.',
    data: {recipe: {id: 'kbb', title: '김치볶음밥', meta: '한식 · 15분 · 쉬움'}},
    components: [
      {id: 'root', component: 'Column', children: ['pick']},
      {id: 'pick', component: 'RecipePickCard', recipeId: {path: '/recipe/id'}, title: {path: '/recipe/title'}, meta: {path: '/recipe/meta'}, action: {name: 'select_recipe', context: {recipeId: {path: '/recipe/id'}}}},
    ],
  }),
};

export const 카탈로그_밖의_부품 = {
  name: '카탈로그에 없는 부품 (안전 장치)',
  render: () => demo({
    title: '카탈로그에 없는 부품은 그리지 않아요',
    note: '에이전트가 MapView처럼 정의되지 않은 부품을 보내면, 앱은 안내 문구만 보여 주고 나머지는 정상으로 그려요.',
    components: [
      {id: 'root', component: 'Column', children: ['ok', 'bad']},
      {id: 'ok', component: 'Notice', tone: 'tip', text: '이 카드는 카탈로그에 있어서 정상으로 그려져요.'},
      {id: 'bad', component: 'MapView', place: '마트'},
    ],
  }),
};

export const 답변_카드 = {
  name: '답변 카드 (답변 + 변경 표 + 주의 + 다음 행동)',
  render: () => demo({
    title: '답변도 카드 하나로 와요',
    note: '답변, 변경 전후 표, 주의 문구, 다음 행동 버튼이 한 카드에 담겨요. (현재 앱은 근거 단계 배지와 출처 카드는 화면에 그리지 않아요.)',
    components: [
      {id: 'root', component: 'AnswerCard', answer: '김치는 중불에서 2분 정도 먼저 볶아 주세요.', tier: 'doc',
        table: [['김치', '150g', '200g']],
        warn: '김치가 타지 않게 중간에 저어 주세요.',
        pending: {label: '이 단계로 이동', action: {name: 'go_step', context: {stepNo: 2}}}},
    ],
  }),
};
