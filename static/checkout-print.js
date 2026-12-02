(() => {
  const form = document.querySelector('[data-checkout-form]');
  const dialog = document.querySelector('[data-print-dialog]');
  if (!form || !dialog || typeof dialog.showModal !== 'function') return;
  const choice = form.elements.print_term;
  const fallback = form.querySelector('[data-print-fallback]');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let approved = false;
  let closing = false;
  let opener = null;
  fallback.hidden = true;

  async function close() {
    if (closing) return;
    closing = true;
    if (!reduced.matches && typeof dialog.animate === 'function') {
      await dialog.animate([{opacity: 1, transform: 'translateY(0) scale(1)'},
        {opacity: 0, transform: 'translateY(12px) scale(.98)'}],
        {duration: 160, easing: 'ease-in', fill: 'forwards'}).finished.catch(() => {});
    }
    dialog.close();
    dialog.getAnimations().forEach(animation => animation.cancel());
    closing = false;
    opener?.focus();
  }

  form.addEventListener('submit', event => {
    if (approved) {
      form.querySelector('button[type=submit]').disabled = true;
      form.setAttribute('aria-busy', 'true');
      return;
    }
    event.preventDefault();
    if (!form.reportValidity()) return;
    opener = event.submitter || document.activeElement;
    dialog.showModal();
    if (!reduced.matches && typeof dialog.animate === 'function') {
      dialog.animate([{opacity: 0, transform: 'translateY(18px) scale(.96)'},
        {opacity: 1, transform: 'translateY(0) scale(1)'}],
        {duration: 280, easing: 'cubic-bezier(.22,.7,.25,1)'});
    }
  });
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  dialog.querySelector('[data-print-cancel]').addEventListener('click', close);
  dialog.querySelectorAll('[data-print-choice]').forEach(button => {
    button.addEventListener('click', async () => {
      if (closing || approved) return;
      choice.value = button.dataset.printChoice;
      dialog.querySelectorAll('button').forEach(item => { item.disabled = true; });
      await close();
      approved = true;
      form.requestSubmit();
    });
  });
})();
