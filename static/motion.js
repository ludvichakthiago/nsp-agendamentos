/* Movimento progressivo: nunca intercepta navegacao, login ou envio de formularios. */
(() => {
  'use strict';
  const scope = document.body.dataset.uiMotion;
  if (!['ti', 'user', 'login'].includes(scope)) return;
  const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
  const running = new Map();
  const ease = 'cubic-bezier(.22,.7,.25,1)';

  function stop(node) {
    const previous = running.get(node);
    if (previous) { running.delete(node); previous.cancel(); }
  }
  function play(node, frames, options, finish = () => {}) {
    stop(node);
    if (preference.matches || typeof node.animate !== 'function') { finish(); return; }
    let animation;
    try { animation = node.animate(frames, {duration:300, easing:ease, ...options}); }
    catch (_) { finish(); return; }
    running.set(node, animation);
    animation.finished.then(() => {
      if (running.get(node) !== animation) return;
      running.delete(node); finish(); animation.cancel();
    }).catch(() => {});
  }
  function enter(node, delay = 0, distance = 12) {
    if (!node) return;
    play(node, [{opacity:0, transform:`translateY(${distance}px)`}, {opacity:1, transform:'translateY(0)'}],
      {duration:340, delay, fill:'backwards'});
  }
  // Consumido pelos componentes existentes; nao altera APIs, dados ou permissoes.
  window.NSPMotion = {
    show(node) {
      const entering = node.hidden || node.inert || node.tagName === 'DIALOG';
      stop(node); node.hidden = false; node.inert = false;
      if (entering) enter(node, 0, 10);
    },
    hide(node, finish = () => { node.hidden = true; }) {
      node.inert = true;
      play(node, [{opacity:1, transform:'translateY(0)'}, {opacity:0, transform:'translateY(8px)'}],
        {duration:170, fill:'forwards'}, finish);
    },
  };
  preference.addEventListener('change', () => {
    // Encerra imediatamente os efeitos e aplica o estado final de cada componente.
    if (preference.matches) for (const animation of running.values()) animation.finish();
  });

  if (scope === 'login') {
    document.querySelectorAll('.login-story, .login-card').forEach((node, index) => enter(node, index * 65));
  } else {
    const selectors = ['#main > .page-heading', '#main > .panel', '#main > .metrics > .metric',
      '#main > .two-columns > .panel', '#main > .equipment-grid > .equipment-card',
      '.booking-page > .page-heading', '.booking-page > .steps', '.booking-page > .panel'];
    document.querySelectorAll(selectors.join(',')).forEach((node, index) => enter(node, Math.min(index * 25, 125)));

    // Expandir observacoes acompanha a altura real, inclusive apos redimensionar.
    document.querySelectorAll('#main details').forEach(details => {
      const summary = details.querySelector(':scope > summary');
      if (!summary) return;
      const clip = document.createElement('div'); clip.className = 'motion-details-clip';
      const inner = document.createElement('div');
      for (const node of [...details.childNodes]) if (node !== summary) inner.append(node);
      clip.append(inner); details.append(clip);
      let expanded = details.open;
      clip.inert = !expanded;
      summary.addEventListener('click', event => {
        event.preventDefault();
        const from = details.open ? clip.getBoundingClientRect().height : 0;
        stop(clip); expanded = !expanded; details.open = true;
        clip.inert = !expanded;
        summary.setAttribute('aria-expanded', String(expanded));
        play(clip, [{height:`${from}px`, opacity:expanded?0.4:1},
          {height:`${expanded ? inner.getBoundingClientRect().height : 0}px`, opacity:expanded?1:0}],
        {duration:280, fill:'both'}, () => { details.open = expanded; });
      });
    });
    document.addEventListener('hnsp:calendar-render', event => enter(event.target.querySelector('#calendar-grid'), 0, 6));
  }
})();
