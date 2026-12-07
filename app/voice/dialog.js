/* 모아쿡 음성 대화 v2
 * - 끊기지 않는 연속 인식(continuous): AI가 말하는 중에도 마이크를 계속 켜 둬서, 사용자가 말을 시작하면 AI 음성을 즉시 멈춘다(바지인).
 * - 스피커 소리가 마이크로 되돌아오는 에코는 '지금 읽는 문장과 겹치는지'로 걸러낸다(이어폰이면 더 정확).
 * - 직접 만든 끝점 감지: 말이 끝났다고 보면 브라우저의 느린 final을 기다리지 않고 바로 보낸다. '응/아니'는 0.35초.
 * - 응/아니 같은 짧은 대답은 직전 되묻기(followup)에 연결해 서버 왕복 없이 바로 이어간다.
 * - 답변은 문장 단위로 읽어서 첫 문장이 바로 나오고, 끊을 때도 즉시 멈춘다.
 */
(() => {
  'use strict';

  const button = document.getElementById('mic');
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const assets = new URL('./', document.currentScript.src);
  const frames = Array.from({length: 9}, (_, i) => new URL(String(i + 1).padStart(2, '0') + '.png', assets).href);
  const effect = new Audio(new URL('toggle.mp3', assets));
  effect.preload = 'auto';

  const store = {
    get: (k, d) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* 저장 불가 */ } },
  };
  const RATES = [1, 1.15, 1.3, 1.5];
  let rate = Number(store.get('moacook.voice.rate', 1.15)) || 1.15;

  /* ───── 패널 ───── */
  const panel = document.createElement('div');
  panel.className = 'voice-panel';
  panel.hidden = true;
  panel.innerHTML = '<img alt=""><div class="vp-body"><strong role="status"></strong>'
    + '<p class="vp-cap" aria-live="polite"></p>'
    + '<div class="vp-btns"><button type="button" class="vp-skip">말 끊기</button>'
    + '<button type="button" class="vp-rate"></button><button type="button" class="vp-off">끝내기</button></div>'
    + '<small>이어폰을 끼면 말을 끊는 게 더 정확해요</small></div>';
  document.getElementById('comp').before(panel);
  const orb = panel.querySelector('img');
  const status = panel.querySelector('strong');
  const caption = panel.querySelector('.vp-cap');
  const rateBtn = panel.querySelector('.vp-rate');
  orb.src = frames[0];
  const showRate = () => { rateBtn.textContent = '속도 ' + rate.toFixed(2).replace(/0$/, '') + '배'; };
  showRate();

  const chatEl = document.getElementById('chat');
  function place() {
    const ph = panel.offsetParent || panel.parentElement, a = ph.getBoundingClientRect(), b = chatEl.getBoundingClientRect();
    panel.style.top = (b.top - a.top) + 'px';
    panel.style.height = b.height + 'px';
  }
  addEventListener('resize', place);

  /* ───── 상태 ───── */
  let enabled = false;       // 음성 대화(마이크 포함) 켜짐
  let rec;                   // 현재 SpeechRecognition
  let animation, wakeLock, fillerTimer, endTimer, restartTimer;
  let generation = 0;
  let recipeOptions = [];
  let followup = null;       // {q, yes, no}
  let utterStart = 0;        // 연속 인식 결과 배열에서 '이번 발화'가 시작되는 위치
  let lastLen = 0;
  let chain = Promise.resolve();
  let pendingTurns = 0;

  const norm = s => String(s || '').toLowerCase().replace(/[^0-9a-z가-힣]/g, '');
  const say = t => { caption.textContent = t || ''; };

  function stopMotion() { clearInterval(animation); animation = undefined; orb.src = frames[0]; }
  function startMotion() {
    if (animation || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let i = 1;
    orb.src = frames[i];
    animation = setInterval(() => { orb.src = frames[++i % frames.length]; }, 75);
  }
  const playEffect = () => { effect.currentTime = 0; return effect.play().catch(() => {}); };

  /* ───── 소리 내어 읽기(TTS): 문장 큐 ───── */
  const speech = window.speechSynthesis;
  let voice = null;
  function pickVoice() {
    const list = (speech?.getVoices() || []).filter(v => /^ko(?:[-_]|$)/i.test(v.lang));
    if (!list.length) return null;
    const score = v => (/natural|neural|online/i.test(v.name) ? 6 : 0) + (/google/i.test(v.name) ? 4 : 0)
      + (/sun-?hi|yuna|heami|seoyeon|injoon/i.test(v.name) ? 3 : 0) + (v.localService ? 1 : 0);
    return list.sort((a, b) => score(b) - score(a))[0];
  }
  speech?.addEventListener?.('voiceschanged', () => { voice = pickVoice(); });

  let speakQ = [];           // 대기 중인 문장
  let speaking = false;
  let spokenTail = '';       // 최근 읽은 말(에코 비교용, 정규화)
  let current = '';
  let ttsToken = 0;
  let onIdle = null;

  function sentences(text) {
    const parts = String(text).replace(/\s+/g, ' ').trim().split(/(?<=[.!?。…])\s+|(?<=요)\s+(?=[가-힣A-Z])/);
    const out = [];
    for (const p of parts) {
      let s = p.trim();
      while (s.length > 140) {                       // 너무 긴 문장은 쉼표/공백에서 나눠 즉시 끊기게 한다
        let cut = s.lastIndexOf(',', 140);
        if (cut < 40) cut = s.lastIndexOf(' ', 140);
        if (cut < 40) cut = 140;
        out.push(s.slice(0, cut + 1).trim());
        s = s.slice(cut + 1).trim();
      }
      if (s) out.push(s);
    }
    return out;
  }

  function pump() {
    if (speaking) return;
    const next = speakQ.shift();
    if (!next) {
      current = '';
      if (onIdle) { const f = onIdle; onIdle = null; f(); }
      return;
    }
    if (!speech || !window.SpeechSynthesisUtterance) { speakQ = []; toast('이 브라우저는 소리로 읽기를 지원하지 않아요.'); return; }
    speaking = true;
    current = next;
    spokenTail = (spokenTail + norm(next)).slice(-500);
    const my = ttsToken;
    const u = new SpeechSynthesisUtterance(next);
    u.lang = 'ko-KR';
    u.rate = rate;
    voice = voice || pickVoice();
    if (voice) u.voice = voice;
    const done = () => {
      if (my !== ttsToken) return;
      speaking = false;
      pump();
    };
    u.onend = done;
    u.onerror = e => {
      if (!['canceled', 'interrupted'].includes(e.error) && my === ttsToken) toast('한국어 소리로 읽기를 사용할 수 없어요. 채팅에서 답변을 확인해 주세요.');
      done();
    };
    speech.speak(u);
    if (enabled) { status.textContent = '말하는 중이에요'; startMotion(); }
  }

  function enqueue(text, {flush = false} = {}) {
    clearTimeout(fillerTimer);
    if (flush) interrupt();
    sentences(text).forEach(s => speakQ.push(s));
    pump();
  }

  function interrupt() {
    ttsToken++;
    speakQ = [];
    speaking = false;
    current = '';
    onIdle = null;
    clearTimeout(fillerTimer);
    speech?.cancel();
    stopMotion();
  }

  /* ───── 에코/끼어들기 판정 ───── */
  const isBusy = () => speaking || speakQ.length > 0;
  function bigrams(s) { const o = []; for (let i = 0; i < s.length - 1; i++) o.push(s.slice(i, i + 2)); return o; }
  function looksLikeEcho(text) {
    if (!isBusy()) return false;
    const n = norm(text);
    if (n.length < 2) return false;
    if (spokenTail.includes(n)) return true;
    const g = bigrams(n);
    if (g.length < 2) return false;
    const hit = g.filter(b => spokenTail.includes(b)).length;
    return hit / g.length >= 0.75;
  }

  /* ───── 짧은 대답(응/아니) ───── */
  const YES = /^(응+|어+|웅|네+|예+|넵|넹|넴|그래+|그럼|좋아(요)?|좋지|맞아(요)?|오케이|오케|ok|okay|ㅇㅇ|ㅇㅋ|해줘|해 줘|알려줘|알려 줘|부탁(해|해요|합니다)|그렇게 (해|해줘|해요)|그거(요)?|하자|할래(요)?|시작해?)$/i;
  const NO = /^(아니+(요|야)?|아뇨|아냐|아니에요|싫어(요)?|괜찮아(요)?|됐어(요)?|노|안 ?할래(요)?|필요 ?없어(요)?|나중에|다음에|패스|별로)$/;
  const quick = t => { const s = t.replace(/[.!?,~\s]+$/g, '').trim(); return YES.test(s) ? 'yes' : NO.test(s) ? 'no' : ''; };
  const STOP = /^(그만|멈춰|멈춰줘|조용히|스톱|stop|잠깐|잠시만|그만해|그만 말해)$/i;

  /* ───── 사용자 발화 처리 ───── */
  async function handleUtterance(text) {
    const turn = generation;
    say('“' + text + '”');
    if (STOP.test(text.replace(/[.!?\s]+$/g, ''))) {
      interrupt();
      status.textContent = '말씀하세요';
      return;
    }
    const kind = quick(text);
    let send = text;
    if (kind && followup) {
      const f = followup;
      followup = null;
      if (kind === 'yes') send = f.yes;
      else {
        if (!f.no) { enqueue('네, 알겠어요. 또 궁금한 게 있으면 말씀해 주세요.', {flush: true}); return; }
        send = f.no;
      }
    } else if (kind === 'no' && !followup) {
      enqueue('네, 알겠어요. 또 궁금한 게 있으면 말씀해 주세요.', {flush: true});
      return;
    } else {
      followup = null;
    }
    // 레시피 목록에서 이름·번호로 고르기
    const wanted = norm(send.replace(/(?:로 할게요?|으로 할게요?| 해줘| 골라줘| 선택해줘| 선택)$/, ''));
    const ord = ({'첫번째': 0, '1번': 0, '일번': 0, '첫째': 0, '두번째': 1, '2번': 1, '이번': 1, '둘째': 1, '세번째': 2, '3번': 2, '삼번': 2, '셋째': 2})[wanted.replace(/(으로|로|해줘|할게요?)$/g, '')];
    const picked = recipeOptions.length === 1 && kind === 'yes' ? recipeOptions[0]
      : recipeOptions.find(o => norm(o.title) === wanted) || (ord !== undefined ? recipeOptions[ord] : null);
    pendingTurns++;
    status.textContent = '답변을 준비하고 있어요';
    // 서버가 느리면 침묵 대신 짧은 추임새를 넣는다. 진짜 답이 오면 바로 끊고 덮어쓴다.
    clearTimeout(fillerTimer);
    fillerTimer = setTimeout(() => { if (pendingTurns && !isBusy()) enqueue(['음, 잠깐만요.', '네, 찾아볼게요.', '잠시만요.'][Date.now() % 3]); }, 1400);
    try {
      if (picked) {
        recipeOptions = [];
        agent('select_recipe', picked.action.context);
      } else {
        await user(send);
      }
    } catch {
      if (turn === generation) { enqueue('죄송해요, 잠깐 문제가 있었어요. 다시 말씀해 주세요.', {flush: true}); }
    } finally {
      pendingTurns = Math.max(0, pendingTurns - 1);
      clearTimeout(fillerTimer);
      if (turn === generation && !isBusy()) status.textContent = '말씀하세요';
    }
  }

  function queueUtterance(text) {
    chain = chain.then(() => handleUtterance(text)).catch(() => {});
  }

  /* ───── 연속 인식 ───── */
  function heard(results) {
    lastLen = results.length;
    let text = '', final = true;
    for (let i = utterStart; i < results.length; i++) {
      text += (text ? ' ' : '') + results[i][0].transcript;
      final = final && results[i].isFinal;
    }
    text = text.trim();
    if (!text) return;
    if (looksLikeEcho(text)) return;          // 내 스피커 소리
    if (isBusy()) {                           // 사용자가 말을 시작했다 → AI는 즉시 입을 닫는다
      interrupt();
    }
    status.textContent = '듣는 중이에요';
    say(text + '…');
    startMotion();
    clearTimeout(endTimer);
    const delay = final ? 120 : quick(text) ? 350 : text.length < 6 ? 650 : 750;
    endTimer = setTimeout(() => {
      utterStart = lastLen;                   // 이후 도착하는 같은 발화의 final은 무시
      stopMotion();
      queueUtterance(text);
    }, delay);
  }

  function listen() {
    if (!enabled || rec) return;
    const s = new Recognition();
    rec = s;
    s.lang = 'ko-KR';
    s.continuous = true;
    s.interimResults = true;
    s.maxAlternatives = 1;
    utterStart = 0;
    lastLen = 0;
    s.onresult = e => { if (rec === s) heard(Array.from(e.results)); };
    s.onerror = e => {
      if (rec !== s) return;
      if (['no-speech', 'aborted', 'network'].includes(e.error)) return;
      shutDown();
      toast(e.error === 'not-allowed' || e.error === 'service-not-allowed'
        ? '브라우저에서 마이크를 허용한 뒤 다시 눌러 주세요.'
        : '음성 인식에 연결하지 못했어요. 잠시 후 다시 시도하거나 채팅에 입력해 주세요.');
    };
    s.onend = () => {                           // 브라우저가 알아서 끊으면 바로 다시 연다
      if (rec !== s) return;
      rec = undefined;
      clearTimeout(restartTimer);
      if (enabled) restartTimer = setTimeout(listen, 120);
    };
    try { s.start(); status.textContent = '말씀하세요'; } catch { rec = undefined; restartTimer = setTimeout(listen, 400); }
  }

  function stopRecognition() {
    clearTimeout(restartTimer);
    clearTimeout(endTimer);
    if (rec) { const old = rec; rec = undefined; try { old.abort(); } catch { /* 이미 종료 */ } }
  }

  /* ───── 켜기/끄기 ───── */
  async function keepAwake() {
    try { wakeLock = await navigator.wakeLock?.request('screen'); } catch { /* 지원 안 함 */ }
  }

  function shutDown() {
    if (!enabled) return;
    enabled = false;
    generation++;
    followup = null;
    recipeOptions = [];
    stopRecognition();
    interrupt();
    stopMotion();
    try { wakeLock?.release(); } catch { /* 무시 */ }
    wakeLock = undefined;
    panel.hidden = true;
    say('');
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', '음성 대화 켜기');
    playEffect();
  }

  button.onclick = () => {
    if (enabled) return shutDown();
    if (!Recognition) return toast('이 브라우저는 음성 인식을 지원하지 않아요. 채팅 입력을 이용해 주세요.');
    if (!window.isSecureContext) return toast('음성 인식은 HTTPS에서 사용할 수 있어요.');
    interrupt();                                // 듣기 버튼으로 읽던 중이면 먼저 멈춘다
    enabled = true;
    panel.hidden = false;
    place();
    status.textContent = '음성 대화를 켜고 있어요';
    button.setAttribute('aria-pressed', 'true');
    button.setAttribute('aria-label', '음성 대화 끄기');
    frames.slice(1).forEach(src => { const p = new Image(); p.src = src; });
    voice = pickVoice();
    playEffect();
    keepAwake();
    listen();                                   // 효과음을 기다리지 않고 바로 듣기 시작
    enqueue('네, 말씀하세요.');
  };

  panel.querySelector('.vp-skip').onclick = () => { interrupt(); status.textContent = '말씀하세요'; };
  panel.querySelector('.vp-off').onclick = shutDown;
  rateBtn.onclick = () => {
    rate = RATES[(RATES.indexOf(rate) + 1) % RATES.length] ?? 1.15;
    store.set('moacook.voice.rate', String(rate));
    showRate();
    enqueue('이 속도로 말할게요.', {flush: true});
  };

  /* ───── 화면(A2UI) → 음성 ───── */
  function expect(f) {
    followup = f && f.yes !== undefined ? {q: f.q || '', yes: f.yes, no: f.no || ''} : null;
    if (followup?.q && enabled) enqueue(followup.q);
  }

  function readSurface(parts) {
    if (!enabled) return;
    const root = parts.find(p => p.id === 'root');
    if (!root) return;
    if (root.component === 'AnswerCard') { recipeOptions = []; return enqueue(root.answer, {flush: true}); }
    if (root.component === 'StepCard') {
      followup = {q: '', yes: '다음 단계', no: '다시 읽어줘'};
      return enqueue([root.stepNo + '단계.', root.title + '.', root.body, root.tip,
        parts.find(p => p.id === 'aw')?.text, '다 하면 응, 이라고 말해 주세요.'].filter(Boolean).join(' '), {flush: true});
    }
    if (root.component === 'IngredientChecklist') {
      recipeOptions = [];
      followup = {q: '', yes: '시작하기', no: ''};
      const ingredients = (root.groups || []).flatMap(group => group.rows.map(r => r.name + ' ' + r.amount));
      const allergy = (root.children || []).includes('alg') && parts.find(p => p.id === 'alg')?.text;
      return enqueue([root.title + ' 재료입니다.', ingredients.join(', '), allergy, '바로 요리를 시작할까요?'].filter(Boolean).join(' '), {flush: true});
    }
    const bubbles = parts.filter(p => p.component === 'Text' && p.variant === 'bubble').map(p => p.text);
    const options = parts.filter(p => p.component === 'RecipePickCard' && p.action?.name === 'select_recipe');
    if (options.length) {
      recipeOptions = options;
      followup = null;
      bubbles.push(options.length === 1 ? options[0].title + '로 할까요?'
        : '선택할 수 있는 레시피는 ' + options.map((p, i) => (i + 1) + '번 ' + p.title).join(', ') + '이에요. 번호나 이름으로 골라 주세요.');
    }
    return enqueue(bubbles.filter(Boolean).join(' '), {flush: true});
  }

  /* 카드의 '듣기' 버튼: 마이크 없이도 소리로만 읽는다(손이 바쁜 요리 중). 같은 버튼을 다시 누르면 멈춘다. */
  let readingKey = '';
  function speak(text, key = '') {
    if (readingKey && readingKey === key && isBusy()) { interrupt(); readingKey = ''; return false; }
    readingKey = key;
    voice = voice || pickVoice();
    enqueue(text, {flush: true});
    return true;
  }

  window.moacookVoice = {
    active: () => enabled, interrupt, read: t => enqueue(t, {flush: true}), readSurface, expect, speak,
    speaking: isBusy, stop: shutDown,
  };
  document.addEventListener('visibilitychange', () => { if (document.hidden) { shutDown(); interrupt(); } });
})();
