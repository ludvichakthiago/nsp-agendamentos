document.addEventListener('DOMContentLoaded', () => {
  const other = document.querySelector('[data-accessory-other]');
  const details = document.querySelector('[data-accessory-details]');
  if (!other || !details) return;
  other.setAttribute('aria-controls', 'accessory-details');
  details.id = 'accessory-details';
  const update = () => {
    details.hidden = !other.checked;
    other.setAttribute('aria-expanded', String(other.checked));
  };
  other.addEventListener('change', update);
  update();
});
