(() => {
  if (!window.fetch || !window.FormData || !window.DOMParser) return;
  const feedback = document.querySelector('#add-cart-feedback');
  if (!feedback) return;
  const label = feedback.querySelector('[data-add-cart-message]');
  let busy = false;

  feedback.querySelector('button').addEventListener('click', () => { feedback.hidden = true; });
  document.addEventListener('submit', async event => {
    const form = event.target.closest('[data-add-to-cart]');
    if (!form) return;
    event.preventDefault();
    if (busy || !form.reportValidity()) return;
    const body = new FormData(form);
    const buttons = [...document.querySelectorAll('[data-add-to-cart] button[type="submit"]')];
    const previousStates = buttons.map(button => button.disabled);
    busy = true;
    buttons.forEach(button => { button.disabled = true; });
    form.setAttribute('aria-busy', 'true');
    feedback.hidden = false;
    feedback.classList.remove('error');
    label.textContent = 'Se adaugă cartea în coș…';
    try {
      // Named form controls can shadow native properties such as form.action.
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body, credentials: 'same-origin' });
      if (!response.ok) throw new Error('Add to cart failed');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const updatedLink = page.querySelector('.cart-link');
      if (!updatedLink) throw new Error('Invalid cart response');
      const cartLink = document.querySelector('.cart-link');
      cartLink.innerHTML = updatedLink.innerHTML;
      cartLink.setAttribute('aria-label', updatedLink.getAttribute('aria-label'));
      const errors = [...page.querySelectorAll('.notice.error, .notice.warning')];
      if (errors.length) {
        feedback.classList.add('error');
        label.textContent = errors.map(notice => notice.textContent.trim()).join(' ');
      } else if (page.querySelector('.notice.success')) {
        label.textContent = `„${form.dataset.bookTitle}” a fost adăugată în coș.`;
      } else {
        throw new Error('Missing confirmation');
      }
    } catch {
      feedback.classList.add('error');
      label.textContent = 'Nu am putut confirma adăugarea. Verifică mai întâi coșul înainte să încerci din nou.';
    } finally {
      busy = false;
      form.removeAttribute('aria-busy');
      buttons.forEach((button, index) => { button.disabled = previousStates[index]; });
    }
  });
})();
