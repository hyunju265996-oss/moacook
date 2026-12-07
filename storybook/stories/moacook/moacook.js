// 모아쿡 실제 앱(app/index.html)을 눈에 안 보이는 iframe으로 한 번 띄우고,
// 거기 들어 있는 진짜 카드 컴포넌트(CAT.*)를 그대로 그려서 Storybook에 보여 준다.
// → 카드 모양을 따로 복사해 두지 않으니 앱을 고치면 Storybook도 같이 바뀐다.
let appPromise;

function copyStyles(doc) {
  doc.querySelectorAll('style, link[rel="stylesheet"]').forEach(node => {
    const clone = node.cloneNode(true);
    if (clone.tagName === 'LINK') clone.href = new URL(node.getAttribute('href'), doc.baseURI).href;
    document.head.appendChild(clone);
  });
  document.documentElement.className = doc.documentElement.className;
  document.body.className = doc.body.className;
}

export function loadApp() {
  if (appPromise) return appPromise;
  appPromise = new Promise((resolve, reject) => {
    const frame = document.createElement('iframe');
    frame.src = '/moacook-app/index.html';
    frame.title = 'moacook-app';
    frame.style.cssText = 'position:absolute;left:-9999px;width:430px;height:900px;border:0';
    frame.onload = () => {
      const win = frame.contentWindow;
      const started = Date.now();
      const wait = () => {
        try {
          if (win.eval('typeof CAT!=="undefined" && typeof h==="function" && R.length>0')) {
            copyStyles(frame.contentDocument);
            return resolve(win);
          }
        } catch { /* 아직 로딩 중 */ }
        if (Date.now() - started > 15000) return reject(new Error('모아쿡 앱을 불러오지 못했어요'));
        setTimeout(wait, 100);
      };
      wait();
    };
    document.body.appendChild(frame);
  });
  return appPromise;
}

/** 카드 하나를 그려 주는 story render 함수를 만든다. */
export function card(name, props = {}, {width = 390} = {}) {
  const box = document.createElement('div');
  box.style.cssText = `max-width:${width}px;margin:16px auto;padding:12px;background:#FFFBF8;border-radius:16px`;
  box.textContent = '불러오는 중…';
  loadApp().then(win => {
    const CAT = win.eval('CAT');
    const ctx = {kids: () => [], act: a => console.log('action', a)};
    box.replaceChildren(CAT[name].render(props, ctx));
  }).catch(e => { box.textContent = String(e.message || e); });
  return box;
}

/**
 * A2UI 메시지(components 목록)를 앱과 같은 규칙으로 그려 주는 함수.
 * 앱의 build()와 같은 일을 하되, 사용자가 누른 행동(action)은 앱 에이전트로 보내지 않고
 * onAction 으로만 넘긴다. → 스토리북에서 눌러도 서버 호출이 일어나지 않는다.
 */
export function surface(components, data = {}, {width = 390, onAction} = {}) {
  const box = document.createElement('div');
  box.style.cssText = `max-width:${width}px;margin:16px auto;padding:12px;background:#FFFBF8;border-radius:16px`;
  box.textContent = '불러오는 중…';
  loadApp().then(win => {
    const CAT = win.eval('CAT');
    const val = win.eval('val');
    const comps = {};
    components.forEach(c => { comps[c.id] = c; });
    const build = id => {
      const c = comps[id];
      if (!c) return document.createElement('span');
      const def = CAT[c.component];
      if (!def) {
        const warn = document.createElement('div');
        warn.className = 'warn';
        warn.textContent = '지원하지 않는 컴포넌트예요: ' + c.component;
        return warn;
      }
      const p = {};
      for (const k in c) if (k !== 'id' && k !== 'component' && k !== 'children') p[k] = val(c[k], data);
      return def.render(p, {kids: () => (c.children || []).map(build), act: a => (onAction || console.log)(a)});
    };
    box.replaceChildren(build('root'));
  }).catch(e => { box.textContent = String(e.message || e); });
  return box;
}
