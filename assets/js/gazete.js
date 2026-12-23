/* Gazete Antalya • Manşet, son gelişmeler, yazar şeridi ve okuma ayarları */
(function () {
  'use strict';
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const behavior = () => reduce.matches ? 'auto' : 'smooth';
  const each = (selector, fn) => document.querySelectorAll(selector).forEach(fn);
  each('[data-dizi]', root => {
    const items = Array.from(root.querySelectorAll('[data-sayfa]'));
    const dots = root.querySelectorAll('[data-sec]');
    const arrows = root.querySelector('.ga-oklar');
    if (items.length < 2) { if (arrows) arrows.hidden = true; return; }
    let pos = 0;
    function show(i) {
      pos = (i + items.length) % items.length;
      const counter = root.querySelector("[data-sira]");
      if (counter) counter.textContent = String(pos + 1).padStart(2,"0");
      items.forEach((item, n) => { item.hidden = n !== pos; });
      dots.forEach((button, n) => button.setAttribute('aria-pressed', String(n === pos)));
    }
    dots.forEach((dot, n) => dot.addEventListener('click', () => show(n)));
    arrows.querySelector('[data-once]').addEventListener('click', () => show(pos - 1));
    arrows.querySelector('[data-sonra]').addEventListener('click', () => show(pos + 1));
    root.addEventListener('keydown', e => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      const link = e.target.closest('a');
      show(pos + (e.key === 'ArrowRight' ? 1 : -1));
      if (link) (items[pos].querySelector('a') || items[pos]).focus({preventScroll:true});
      else if (e.target.hasAttribute('data-sec')) dots[pos].focus({preventScroll:true});
    });
    let start = null;
    root.addEventListener('touchstart', e => { start = e.touches.length === 1 ? e.touches[0] : null; }, {passive:true});
    root.addEventListener('touchend', e => {
      if (!start) return;
      const dx = e.changedTouches[0].clientX - start.clientX;
      if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(e.changedTouches[0].clientY - start.clientY)*1.5) show(pos+(dx<0?1:-1));
      start = null;
    }, {passive:true});
  });
  each('[data-yazarlar]', root => {
    const strip = root.querySelector('.yazar-serit');
    const arrows = root.querySelector('.ga-oklar');
    if (!strip || !strip.children.length) { arrows.hidden = true; return; }
    const prev = arrows.querySelector('[data-once]'), next = arrows.querySelector('[data-sonra]');
    function state() {
      arrows.hidden = strip.scrollWidth <= strip.clientWidth + 1;
      prev.disabled = strip.scrollLeft < 2;
      next.disabled = strip.scrollLeft + strip.clientWidth >= strip.scrollWidth - 2;
    }
    function go(dir) {
      const gap = parseFloat(getComputedStyle(strip).columnGap) || 0;
      strip.scrollBy({left:dir*(strip.firstElementChild.getBoundingClientRect().width+gap),behavior:behavior()});
    }
    prev.onclick = () => go(-1);
    next.onclick = () => go(1);
    strip.addEventListener('scroll', state, {passive:true});
    window.addEventListener('resize', state);
    state();
  });
  const story = document.querySelector('#haber-metni');
  if (story) {
    let step = 0;
    try { step = Math.max(-1, Math.min(3, parseInt(localStorage.getItem('ga-yazi'),10)||0)); } catch (_) {}
    const update = () => {
      story.style.setProperty('--okuma-farki', (step*2)+'px');
      each('[data-boy]', b => { b.disabled = +b.dataset.boy < 0 ? step <= -1 : step >= 3; });
    };
    each('[data-boy]', b => b.addEventListener('click', () => {
      step = Math.max(-1, Math.min(3, step + Number(b.dataset.boy)));
      try { localStorage.setItem('ga-yazi', String(step)); } catch (_) {}
      update();
    }));
    update();
  }
  const header = document.querySelector('.ga-bas');
  function dismiss(restore) {
    if (!header) return;
    const btn = header.querySelector('[data-ac][aria-expanded=true]');
    if (!btn) return;
    btn.setAttribute('aria-expanded', 'false');
    document.getElementById(btn.dataset.ac).hidden = true;
    if (restore) btn.focus({preventScroll:true});
  }
  document.addEventListener('keydown', e => { if (e.key === 'Escape') dismiss(true); });
  document.addEventListener('click', e => { if (!e.target.closest('.ga-bas')) dismiss(false); });
})();
