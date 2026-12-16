(() => {
  const form = document.querySelector('#checkout-form');
  const button = document.querySelector('#place-order');
  document.querySelector('#checkout-errors')?.focus();
  if (!form || !button) return;
  form.addEventListener('submit', event => {
    if (!form.checkValidity() || button.disabled) { event.preventDefault(); return; }
    button.disabled = true;
    button.textContent = 'Se înregistrează comanda…';
    form.setAttribute('aria-busy', 'true');
  });
  window.addEventListener('pageshow', () => {
    button.disabled = false;
    button.textContent = button.dataset.label;
    form.removeAttribute('aria-busy');
  });
})();
