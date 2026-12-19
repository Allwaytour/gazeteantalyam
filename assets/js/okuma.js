(function () {
  'use strict';
  const html = document.documentElement;
  const theme = document.querySelector('[data-tema-sec]');
  function display() {
    const dark = html.dataset.tema === 'gece';
    theme.setAttribute('aria-pressed', String(dark));
    theme.title = dark ? 'Gündüz moduna geç' : 'Gece moduna geç';
    document.querySelector('meta[name="theme-color"]').content = dark ? '#101b22' : '#19323e';
  }
  if (theme) {
    display();
    window.addEventListener('pageshow', () => {
      try {
        const t = localStorage.getItem('ga-tema');
        if (t === 'gece' || t === 'gunduz') html.dataset.tema = t;
      } catch (_) {}
      display();
    });
    theme.onclick = () => {
      html.dataset.tema = html.dataset.tema === 'gece' ? 'gunduz' : 'gece';
      try { localStorage.setItem('ga-tema', html.dataset.tema); } catch (_) {}
      display();
    };
  }
  const active = document.querySelector('.ga-yerler [aria-current]');
  if (active) active.parentElement.scrollLeft = active.offsetLeft - active.parentElement.clientWidth/2 + active.offsetWidth/2;
  const video = document.querySelector('[data-galeri]');
  if (video) {
    video.hidden = false;
    const grid = document.getElementById('ig-galeri');
    video.onclick = () => {
      grid.hidden = !grid.hidden;
      video.setAttribute('aria-expanded', String(!grid.hidden));
      video.textContent = grid.hidden ? 'Galeriyi aç' : 'Galeriyi kapat';
      grid.querySelectorAll('[data-ig-src]').forEach(slot => {
        slot.replaceChildren();
        if (grid.hidden) return;
        const url = new URL(slot.dataset.igSrc);
        if (url.origin !== 'https://www.instagram.com') return;
        const frame = document.createElement('iframe');
        frame.loading = 'lazy';
        frame.referrerPolicy = 'no-referrer';
        frame.title = slot.dataset.ad;
        frame.src = url.href;
        frame.allowFullscreen = true;
        slot.appendChild(frame);
      });
    };
  }

  const article = document.querySelector('[data-kaydir]');
  const body = document.getElementById('haber-metni');
  if (body) {
    const bar = document.createElement('div');
    bar.className = 'ga-okunan';
    bar.setAttribute('aria-hidden','true');
    document.body.appendChild(bar);
    let queued = false;
    function update() {
      queued = false;
      const rect = body.getBoundingClientRect();
      const seen = Math.max(0, Math.min(1, (window.innerHeight - rect.top)/rect.height));
      bar.style.transform = 'scaleX(' + seen + ')';
    }
    function request() {
      if (!queued) window.requestAnimationFrame(update);
      queued = true;
    }
    window.addEventListener('scroll',request,{passive:true});
    window.addEventListener('resize',request);
    window.addEventListener('load',request);
    if ('ResizeObserver' in window) new ResizeObserver(request).observe(body);
    update();
  }
  if (!article) return;
  let start = null;
  const zoomed = () => window.visualViewport && window.visualViewport.scale > 1.01;
  article.addEventListener('touchstart', e => {
    start = null;
    if (e.touches.length !== 1 || zoomed() || e.target.closest('a,button,input,select,textarea,iframe,video,table,pre,[contenteditable]')) return;
    const t = e.touches[0];
    if (t.clientX < 32 || t.clientX > window.innerWidth - 32) return;
    start = {x:t.clientX, y:t.clientY, time:e.timeStamp};
  }, {passive:true});
  article.addEventListener('touchmove', e => {
    if (start && (e.touches.length !== 1 || Math.abs(e.touches[0].clientY-start.y)>42)) start = null;
  }, {passive:true});
  article.addEventListener('touchcancel', () => { start = null; }, {passive:true});
  article.addEventListener('touchend', e => {
    const from = start;
    start = null;
    if (!from || e.touches.length || zoomed() || e.timeStamp - from.time > 600 || String(window.getSelection()).trim()) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - from.x;
    if (Math.abs(dx) < Math.max(82,window.innerWidth*.23) || Math.abs(t.clientY-from.y) > Math.min(42,Math.abs(dx)/3)) return;
    const target = article.querySelector(dx < 0 ? '[data-yon=sol]' : '[data-yon=sag]');
    if (target) window.location.assign(target.href);
  }, {passive:true});
})();
