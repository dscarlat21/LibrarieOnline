(() => {
  const content = document.querySelector('#cart-content');
  if (!content || !window.fetch || !window.FormData) return;
  const status = document.querySelector('#cart-status');
  const retry = document.querySelector('#cart-retry');
  const queue = new Map();
  const timers = new Map();
  let running = false;
  let failed = false;
  let latestPage = null;
  let errors = [];
  let checkoutUrl = null;

  function enhance() {
    content.querySelectorAll('[data-cart-submit]').forEach(button => { button.hidden = true; });
  }

  function pending() { return running || timers.size > 0 || queue.size > 0; }

  function settle() {
    if (pending() || failed || !latestPage) return;
    const focusedId = document.activeElement?.id;
    content.innerHTML = latestPage.querySelector('#cart-content').innerHTML;
    const cartLink = document.querySelector('.cart-link');
    const updatedLink = latestPage.querySelector('.cart-link');
    if (cartLink && updatedLink) {
      cartLink.innerHTML = updatedLink.innerHTML;
      cartLink.setAttribute('aria-label', updatedLink.getAttribute('aria-label'));
    }
    enhance();
    document.getElementById(focusedId)?.focus({ preventScroll: true });
    status.textContent = errors.length ? errors.join(' ') : 'Coșul a fost actualizat.';
    content.removeAttribute('aria-busy');
    const destination = checkoutUrl;
    checkoutUrl = null;
    latestPage = null;
    if (destination && !errors.length && content.querySelector('[data-cart-checkout]')) {
      window.location.assign(destination);
    }
    errors = [];
  }

  async function drain() {
    if (running || failed) return;
    const entry = queue.entries().next().value;
    if (!entry) { settle(); return; }
    const [key, job] = entry;
    queue.delete(key);
    running = true;
    status.textContent = 'Se actualizează coșul…';
    content.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(job.url, { method: 'POST', body: job.body, credentials: 'same-origin' });
      if (!response.ok) throw new Error('Cart request failed');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!page.querySelector('#cart-content')) throw new Error('Invalid cart response');
      latestPage = page;
      page.querySelectorAll('.notice.error').forEach(notice => errors.push(notice.textContent.trim()));
    } catch {
      // Cantitățile sunt absolute: reîncercarea nu dublează produsele.
      if (!queue.has(key)) queue.set(key, job);
      failed = true;
      checkoutUrl = null;
      status.textContent = 'Modificările nu au putut fi confirmate. Verifică legătura și reîncearcă actualizarea.';
      retry.hidden = false;
      content.removeAttribute('aria-busy');
    } finally {
      running = false;
    }
    if (!failed) drain();
  }

  function enqueue(form) {
    const key = form.dataset.bookId;
    clearTimeout(timers.get(key)?.timer);
    timers.delete(key);
    if (!form.reportValidity()) {
      checkoutUrl = null;
      status.textContent = 'Cantitatea introdusă nu este validă. Corectează câmpul pentru a actualiza coșul.';
      if (!pending()) content.removeAttribute('aria-busy');
      return;
    }
    queue.set(key, { url: form.action, body: new FormData(form) });
    drain();
  }

  content.addEventListener('input', event => {
    const input = event.target.closest('input[type="number"][name="quantity"]');
    if (!input) return;
    const form = input.form;
    const key = form.dataset.bookId;
    clearTimeout(timers.get(key)?.timer);
    timers.set(key, { form, timer: setTimeout(() => enqueue(form), 500) });
    status.textContent = 'Se actualizează coșul…';
  });

  content.addEventListener('submit', event => {
    const form = event.target.closest('[data-cart-form]');
    if (!form) return;
    event.preventDefault();
    enqueue(form);
  });

  content.addEventListener('click', event => {
    const link = event.target.closest('[data-cart-checkout]');
    if (!link) return;
    for (const input of content.querySelectorAll('input[type="number"][name="quantity"]')) {
      if (!input.checkValidity()) { event.preventDefault(); input.reportValidity(); return; }
    }
    if (!pending() && !failed) return;
    event.preventDefault();
    if (failed) { retry.focus(); return; }
    checkoutUrl = link.href;
    for (const { form, timer } of [...timers.values()]) {
      clearTimeout(timer);
      if (!form.checkValidity()) { form.reportValidity(); checkoutUrl = null; return; }
      enqueue(form);
    }
  });

  retry.addEventListener('click', () => {
    failed = false;
    retry.hidden = true;
    drain();
  });
  status.hidden = false;
  status.textContent = 'Cantitățile și totalul se actualizează automat.';
  enhance();
})();
