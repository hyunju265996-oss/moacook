/* v15: 듣기 버튼 · 재료 중심 냉장고 추천 · 사진 자동 불러오기
 * index.html의 인라인 스크립트 뒤에 로드된다(전역 h, R, PH, photoOf, dishSVG, API 등을 그대로 쓴다).
 */
(() => {
  'use strict';

  /* ───── 1) 레시피 카드의 '듣기' ───── */
  const voice = () => window.moacookVoice;

  function listenRow(getText, key, withMic) {
    const row = h('div', 'mc-listen-row');
    const btn = h('button', 'mc-listen', ['🔊 듣기']);
    btn.type = 'button';
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('aria-label', '소리로 듣기');
    let timer;
    const reset = () => { clearInterval(timer); btn.setAttribute('aria-pressed', 'false'); btn.firstChild.textContent = '🔊 듣기'; };
    btn.onclick = () => {
      const v = voice();
      if (!v) return;
      const started = v.speak(getText(), key);
      if (!started) { reset(); return; }
      btn.setAttribute('aria-pressed', 'true');
      btn.firstChild.textContent = '⏹ 멈추기';
      clearInterval(timer);
      timer = setInterval(() => { if (!v.speaking() || !btn.isConnected) reset(); }, 400);
    };
    row.appendChild(btn);
    if (withMic) {
      const mic = h('button', 'mc-listen', ['🎙 말로 진행']);
      mic.type = 'button';
      mic.title = '"다음", "다시 읽어줘"라고 말해서 손 안 대고 진행해요';
      mic.onclick = () => { const m = document.getElementById('mic'); if (m && !voice()?.active()) m.click(); else toast('이미 음성 대화 중이에요.'); };
      row.appendChild(mic);
    }
    return row;
  }

  {
    const ing = CAT.IngredientChecklist.render;
    CAT.IngredientChecklist.render = (p, c) => {
      const box = ing(p, c);
      const text = () => (p.title || '') + ' 재료입니다. ' + (p.groups || []).flatMap(g => g.rows.map(r => r.name + ' ' + r.amount)).join(', ') + '.';
      box.appendChild(listenRow(text, 'ing:' + p.recipeId, false));
      return box;
    };
    const step = CAT.StepCard.render;
    CAT.StepCard.render = (p, c) => {
      const box = step(p, c);
      const text = () => [p.stepNo + '단계.', p.title + '.', p.body, p.tip && ('팁. ' + p.tip)].filter(Boolean).join(' ');
      box.appendChild(listenRow(text, 'step:' + p.recipeId + ':' + p.stepNo, true));
      return box;
    };
  }

  /* ───── 2) 냉장고 재료 추천: 그 재료가 '중심'인 레시피만 ───── */
  {
    const base = pantry;
    const ALT = {달걀: ['계란'], 계란: ['달걀'], 돼지고기: ['돼지'], 소고기: ['쇠고기'], 닭고기: ['닭']};
    pantry = function (M) {
      const had = haveFn(M);
      const items = M.filter(m => !STAPLE.test(m)).map(m => m.replace(/\s/g, ''));
      const names = [...new Set(items.flatMap(m => [m, ...(ALT[m] || [])]))];
      return base(M).map(x => {
        const name = String(x.r.name).replace(/\s/g, '');
        const title = names.some(m => name.includes(m));
        const main = coreOf(x.r).slice(0, 2).some(had);       // 재료 목록 맨 앞(주재료)에 있는가
        return {...x, title, main, extra: x.total - x.have};
      }).filter(x => x.title || x.ratio >= 0.5 || (x.main && x.total <= 3))   // 부재료로만 들어간 레시피는 뺀다
        .sort((a, b) => Number(b.title) - Number(a.title) || b.ratio - a.ratio || a.extra - b.extra || b.total - a.total);
    };
  }

  /* ───── 2-1) 쉬운 계량: 밥·김치처럼 g으로만 남던 재료도 공기/종이컵으로 ───── */
  {
    MEAS.unshift([/김치/, 25, 150]);
    const base = easyAmt;
    easyAmt = function (name, a, u) {
      if (u === 'g' && /^(밥|쌀밥|공기밥|흰밥|찬밥)$/.test(String(name).trim())) {
        const n = Math.round((a / 210) * 2) / 2;
        return (n >= 0.5 ? frac(n) : '반') + '공기';
      }
      return base(name, a, u);
    };
  }

  /* ───── 3) 사진: 느린 로딩 표시, 프록시 재시도, 기본 레시피 사진 자동 찾기 ───── */
  document.addEventListener('load', e => { if (e.target?.classList?.contains('mc-photo-wait')) e.target.classList.remove('mc-photo-wait'); }, true);
  document.addEventListener('error', e => {      // 단계 사진 등 다른 <img>: 직접 주소가 막히면 서버 프록시로 한 번 더
    const img = e.target;
    if (img?.tagName !== 'IMG' || img.dataset.dishPhoto || img.dataset.proxied) return;
    const via = _proxyImg(img.getAttribute('src') || '');
    if (via) { img.dataset.proxied = '1'; img.src = via; }
  }, true);

  const SIM = {};
  const cache = new Map();
  const saved = (() => { try { return JSON.parse(localStorage.getItem('moacook.photo.v1') || '{}'); } catch { return {}; } })();
  const persist = () => { try { localStorage.setItem('moacook.photo.v1', JSON.stringify(saved)); } catch { /* 가득 참 */ } };

  async function ask(title) {
    try {
      const r = await fetch(API_BASE + '/api/recipes/photo?title=' + encodeURIComponent(title));
      if (!r.ok) return null;
      return (await r.json()).photo || null;
    } catch { return null; }
  }

  function find(recipe) {
    const full = String(recipe.name).replace(/\([^)]*\)/g, '').trim();
    if (saved[full]) return Promise.resolve(saved[full]);
    if (!cache.has(full)) {
      cache.set(full, (async () => {
        const words = full.split(/\s+/);
        for (const q of [...new Set([full, words[words.length - 1]])]) {
          if (q.length < 2) continue;
          const hit = await ask(q);
          if (hit?.url) {
            const out = {url: hit.url, exact: !!hit.exact && q === full};
            saved[full] = out; persist();
            return out;
          }
        }
        return null;
      })());
    }
    return cache.get(full);
  }

  function badge(frame, id) {
    if (!frame?.classList?.contains('img')) return;
    frame.querySelectorAll('.imgtype').forEach(b => { if (/일러스트/.test(b.textContent)) b.remove(); });
    if (SIM[id] && !frame.querySelector('.imgtype.sim')) {
      const b = h('span', 'imgtype sim', ['비슷한 요리 사진']);
      frame.appendChild(b);
    }
  }

  async function fill(el) {
    const id = el.dataset.dishPlaceholder;
    el.dataset.dishPlaceholder = '';          // 중복 요청 방지
    const recipe = R.find(r => r.id === id);
    if (!recipe || recipe.srv || photoOf(recipe) || !API.on) { el.dataset.dishPlaceholder = id; return; }
    const hit = await find(recipe);
    if (!hit) { el.dataset.dishPlaceholder = id + ''; el.dataset.photoMiss = '1'; return; }
    const url = _https(hit.url);
    if (!url) return;
    PH[id] = url;
    if (!hit.exact) SIM[id] = true;
    if (!el.isConnected) return;
    const frame = el.parentElement;
    el.outerHTML = dishSVG(recipe);
    badge(frame, id);
  }

  let scheduled = false;
  function scan() {
    scheduled = false;
    document.querySelectorAll('[data-dish-placeholder]:not([data-photo-miss])').forEach(el => { if (el.dataset.dishPlaceholder) fill(el); });
    document.querySelectorAll('img[data-dish-photo]').forEach(img => { if (SIM[img.dataset.dishPhoto]) badge(img.parentElement, img.dataset.dishPhoto); });
  }
  new MutationObserver(() => { if (!scheduled) { scheduled = true; setTimeout(scan, 80); } })
    .observe(document.body, {childList: true, subtree: true});
  setTimeout(scan, 600);
})();
