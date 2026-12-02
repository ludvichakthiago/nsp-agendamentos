/* Executado no head para aplicar a preferência antes da primeira pintura. */
(() => {
  const root = document.documentElement;
  const ti = root.dataset.account === 'ti';
  const key = ti ? 'hnsp.theme.ti' : 'hnsp.theme';
  const defaultTheme = ti ? 'dark' : 'light';
  let theme = defaultTheme;
  try { const saved = localStorage.getItem(key); if (['dark', 'light'].includes(saved)) theme = saved; } catch (_) { /* Preferência só nesta página. */ }
  function apply(value) {
    theme = value === 'dark' ? 'dark' : 'light';
    root.dataset.theme = theme;
    root.style.colorScheme = theme;
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      const dark = theme === 'dark';
      button.hidden = false;
      button.setAttribute('aria-pressed', String(dark));
      button.title = dark ? 'Ativar modo claro' : 'Ativar modo escuro';
      button.querySelector('[data-theme-label]').textContent = dark ? 'Modo claro' : 'Modo escuro';
      button.querySelector('[data-theme-icon]').textContent = dark ? '☀' : '☾';
    });
  }
  apply(theme);
  document.addEventListener('DOMContentLoaded', () => {
    apply(theme);
    document.querySelectorAll('[data-theme-toggle]').forEach(button => button.addEventListener('click', () => {
      apply(theme === 'dark' ? 'light' : 'dark');
      try { localStorage.setItem(key, theme); } catch (_) { /* Continua funcionando sem armazenamento. */ }
    }));
  });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) apply(event.newValue || defaultTheme);
  });
})();
