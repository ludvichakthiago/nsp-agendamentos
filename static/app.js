document.addEventListener('submit', event => {
  if (event.defaultPrevented) return;
  const form = event.target;
  if (!form.checkValidity()) return;
  const submitter = event.submitter;
  // Não desabilitar o botão: seu name/value faz parte da confirmação no servidor.
  if (form.dataset.submitting) { event.preventDefault(); return; }
  form.dataset.submitting = 'true';
  if (submitter) { submitter.setAttribute('aria-disabled', 'true'); submitter.classList.add('submitting'); }
});
window.addEventListener('pageshow', () => {
  document.querySelectorAll('form').forEach(form => delete form.dataset.submitting);
  document.querySelectorAll('.submitting').forEach(button => { button.removeAttribute('aria-disabled'); button.classList.remove('submitting'); });
});

document.querySelectorAll('[data-expand-metrics]').forEach(container => {
  const button = container.querySelector('.metrics-toggle');
  const panel = container.querySelector('.metrics-reveal');
  const label = button.querySelector('[data-metrics-label]');
  container.dataset.enhanced = 'true';
  panel.setAttribute('aria-hidden', 'true');
  panel.inert = true;
  button.hidden = false;
  button.addEventListener('click', () => {
    const expanded = button.getAttribute('aria-expanded') !== 'true';
    container.classList.toggle('is-expanded', expanded);
    button.setAttribute('aria-expanded', String(expanded));
    panel.setAttribute('aria-hidden', String(!expanded));
    panel.inert = !expanded;
    label.textContent = expanded ? 'Ver menos' : 'Ver mais';
  });
});
