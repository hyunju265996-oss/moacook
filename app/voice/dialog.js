(() => {
  'use strict';

  const button = document.getElementById('mic');
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const assets = new URL('./', document.currentScript.src);
  const frames = Array.from({length: 9}, (_, i) => new URL(String(i + 1).padStart(2, '0') + '.png', assets).href);
  const effect = new Audio(new URL('toggle.mp3', assets));
  effect.preload = 'auto';

  const panel = document.createElement('div');
  panel.className = 'voice-panel';
  panel.hidden = true;
  panel.innerHTML = '<img alt=""><div><strong role="status"></strong><small>AI 생성 한국어 음성</small></div>';
  document.getElementById('comp').before(panel);
  const orb = panel.querySelector('img');
  const status = panel.querySelector('strong');
  const disclosure = panel.querySelector('small');
  orb.src = frames[0];

  let enabled = false;
  let recognition, animation, restart, playback, request, settleAudio;
  let generation = 0;
  let pending = 0;
  let queue = Promise.resolve();
  let queued = 0;
  let currentRead = 0;
  let recipeOptions = [];

  function stopMotion() {
    clearInterval(animation);
    animation = undefined;
    orb.src = frames[0];
  }

  function startMotion() {
    if (animation || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let i = 1;
    orb.src = frames[i];
    animation = setInterval(() => { orb.src = frames[++i % frames.length]; }, 75);
  }

  function playEffect() {
    effect.currentTime = 0;
    return effect.play().catch(() => {});
  }

  function pauseRecognition() {
    clearTimeout(restart);
    stopMotion();
    if (recognition) {
      const old = recognition;
      recognition = undefined;
      old.abort();
    }
  }

  function interrupt() {
    currentRead++;
    request?.abort();
    playback?.pause();
    window.speechSynthesis?.cancel();
    settleAudio?.();
    queue = Promise.resolve();
    queued = 0;
  }

  function shutDown() {
    if (!enabled) return;
    enabled = false;
    generation++;
    pending = 0;
    recipeOptions = [];
    pauseRecognition();
    interrupt();
    panel.hidden = true;
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', '음성 대화 켜기');
    playEffect();
  }

  function resumeSoon(delay = 300) {
    clearTimeout(restart);
    if (enabled && !pending && !queued && !recognition) restart = setTimeout(listen, delay);
  }

  function listen() {
    if (!enabled || pending || queued || recognition) return;
    status.textContent = '말씀해 주세요';
    const session = new Recognition();
    recognition = session;
    session.lang = 'ko-KR';
    session.interimResults = true;
    session.continuous = false;
    session.onspeechstart = () => {
      if (recognition !== session) return;
      status.textContent = '듣는 중이에요';
      startMotion();
    };
    session.onspeechend = () => {
      if (recognition !== session) return;
      stopMotion();
      status.textContent = '말씀을 확인하고 있어요';
    };
    session.onresult = async event => {
      if (recognition !== session) return;
      const text = Array.from(event.results).filter(r => r.isFinal).map(r => r[0].transcript).join(' ').trim();
      if (!text) return;
      const turn = generation;
      pending++;
      pauseRecognition();
      status.textContent = '답변을 준비하고 있어요';
      try {
        const normalized = value => value.replace(/[\s.!?]/g, '');
        const requested = normalized(text.replace(/(?:로 할게요|으로 할게요| 해줘| 골라줘| 선택해줘| 선택)$/,''));
        const recipe = recipeOptions.find(option => normalized(option.title) === requested);
        if (recipe) {
          recipeOptions = [];
          agent('select_recipe', recipe.action.context);
        } else {
          await user(text);
        }
      } catch {
        if (turn === generation) status.textContent = '잠시 후 다시 말씀해 주세요';
      } finally {
        if (turn === generation) {
          pending--;
          resumeSoon(500);
        }
      }
    };
    session.onerror = event => {
      if (recognition !== session) return;
      stopMotion();
      if (['no-speech', 'aborted'].includes(event.error)) return;
      shutDown();
      toast(event.error === 'not-allowed' || event.error === 'service-not-allowed'
        ? '브라우저에서 마이크를 허용한 뒤 다시 눌러 주세요.'
        : '음성 인식에 연결하지 못했어요. 잠시 후 다시 시도하거나 채팅에 입력해 주세요.');
    };
    session.onend = () => {
      if (recognition !== session) return;
      recognition = undefined;
      stopMotion();
      resumeSoon();
    };
    try {
      session.start();
    } catch {
      shutDown();
      toast('마이크를 시작하지 못했어요. 다시 시도해 주세요.');
    }
  }

  function waitForAudio(start) {
    return new Promise((resolve, reject) => {
      const finish = error => {
        settleAudio = undefined;
        error ? reject(error) : resolve();
      };
      settleAudio = () => finish();
      start(() => finish(), () => finish(new Error('audio unavailable')));
    });
  }

  async function synthesize(text, turn) {
    const controller = new AbortController();
    request = controller;
    let url;
    try {
      const response = await fetch('/api/voice/speech', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text}),
        signal: controller.signal
      });
      if (!response.ok) throw new Error('speech unavailable');
      const data = await response.blob();
      if (turn !== currentRead) return;
      url = URL.createObjectURL(data);
      disclosure.textContent = 'AI 생성 한국어 음성';
      const audio = new Audio(url);
      playback = audio;
      await waitForAudio((done, failed) => {
        audio.onended = done;
        audio.onerror = failed;
        audio.play().catch(failed);
      });
    } catch {
      if (turn !== currentRead) return;
      if (!window.speechSynthesis) {
        toast('음성 답변을 읽지 못했어요. 채팅에서 확인해 주세요.');
        return;
      }
      disclosure.textContent = '기기 기본 한국어 음성 사용 중';
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = 'ko-KR';
      utterance.voice = speechSynthesis.getVoices().find(v => /^ko(?:-|$)/i.test(v.lang)) || null;
      await waitForAudio((done, failed) => {
        utterance.onend = done;
        utterance.onerror = failed;
        speechSynthesis.speak(utterance);
      }).catch(() => toast('음성 답변을 읽지 못했어요. 채팅에서 확인해 주세요.'));
    } finally {
      if (request === controller) request = undefined;
      if (url) URL.revokeObjectURL(url);
    }
  }

  function read(text) {
    if (!enabled || !text?.trim()) return;
    const turn = currentRead;
    pauseRecognition();
    queued++;
    status.textContent = '음성으로 안내하고 있어요';
    const chunks = text.trim().match(/.{1,950}(?:\s|$)|.{1,950}/gs) || [];
    queue = queue.then(async () => {
      for (const chunk of chunks) {
        if (turn !== currentRead) break;
        if (chunk.trim()) await synthesize(chunk.trim(), turn);
      }
    }).finally(() => {
      if (turn !== currentRead) return;
      queued--;
      resumeSoon(400);
    });
    return queue;
  }

  function readSurface(parts) {
    if (!enabled) return;
    const root = parts.find(p => p.id === 'root');
    if (!root) return;
    if (root.component === 'AnswerCard') return read(root.answer);
    if (root.component === 'StepCard') {
      return read([root.stepNo + '단계.', root.title + '.', root.body, root.tip,
        parts.find(p => p.id === 'aw')?.text].filter(Boolean).join(' '));
    }
    if (root.component === 'IngredientChecklist') {
      recipeOptions = [];
      const ingredients = (root.groups || []).flatMap(group => group.rows.map(r => r.name + ' ' + r.amount));
      const allergy = (root.children || []).includes('alg') && parts.find(p => p.id === 'alg')?.text;
      return read([root.title + ' 재료입니다.', ingredients.join(', '), allergy, '요리를 시작하려면 시작하기라고 말해 주세요.'].filter(Boolean).join(' '));
    }
    const bubbles = parts.filter(p => p.component === 'Text' && p.variant === 'bubble').map(p => p.text);
    const options = parts.filter(p => p.component === 'RecipePickCard' && p.action?.name === 'select_recipe');
    if (options.length) recipeOptions = options;
    if (options.length) bubbles.push('선택할 수 있는 레시피입니다. ' + options.map(p => p.title).join(', ') + '. 원하는 메뉴를 말씀해 주세요.');
    return read(bubbles.filter(Boolean).join(' '));
  }

  button.onclick = () => {
    if (enabled) return shutDown();
    if (!Recognition) return toast('이 브라우저는 음성 인식을 지원하지 않아요. 채팅 입력을 이용해 주세요.');
    if (!window.isSecureContext) return toast('음성 인식은 HTTPS에서 사용할 수 있어요.');
    enabled = true;
    panel.hidden = false;
    status.textContent = '음성 대화를 켜고 있어요';
    button.setAttribute('aria-pressed', 'true');
    button.setAttribute('aria-label', '음성 대화 끄기');
    frames.slice(1).forEach(src => { const preload = new Image(); preload.src = src; });
    const turn = generation;
    disclosure.textContent = 'AI 생성 한국어 음성';
    playEffect();
    // Let the toggle sound finish before opening the recognizer.
    setTimeout(() => { if (turn === generation) listen(); }, 1150);
  };

  window.moacookVoice = {active: () => enabled, interrupt, read, readSurface, stop: shutDown};
  document.addEventListener('visibilitychange', () => { if (document.hidden) shutDown(); });
})();
