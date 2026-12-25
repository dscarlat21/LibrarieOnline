(() => {
  const content = document.querySelector('#cart-content');
  if (!content || !window.fetch || !window.FormData) return;
  const status = document.querySelector('#cart-status');
  const retry = document.querySelector('#cart-retry');
  const undo = document.querySelector('#cart-undo');
  const undoLabel = document.querySelector('#cart-undo-label');
  const undoButton = document.querySelector('#cart-undo-button');
  const queue = new Map();
  const timers = new Map();
  let running = false;
  let failed = false;
  let latestPage = null;
  let errors = [];
  let checkoutUrl = null;
  let lastRemoval = null;
  let undoRestoreKey = null;

  function setStatus(message, state = '') {
    status.textContent = message;
    status.dataset.state = state;
  }

  function updateControls() {
    content.querySelectorAll('.cart-quantity-form').forEach(form => {
      const input = form.querySelector('input[name="quantity"]');
      const quantity = Number(input.value);
      const limit = Number(input.max);
      form.querySelectorAll('[data-quantity-step]').forEach(button => {
        button.hidden = false;
        button.disabled = Number(button.dataset.quantityStep) < 0 ? quantity <= 1 : quantity >= limit;
      });
    });
  }

  function pending() { return running || timers.size > 0 || queue.size > 0; }

  function settle() {
    if (pending() || failed || !latestPage) return;
    const focusedId = document.activeElement?.id;
    const focusedBook = document.activeElement?.closest('[data-cart-form]')?.dataset.bookId;
    content.innerHTML = latestPage.querySelector('#cart-content').innerHTML;
    const cartLink = document.querySelector('.cart-link');
    const updatedLink = latestPage.querySelector('.cart-link');
    if (cartLink && updatedLink) {
      cartLink.innerHTML = updatedLink.innerHTML;
      cartLink.setAttribute('aria-label', updatedLink.getAttribute('aria-label'));
    }
    updateControls();
    const restoredInput = undoRestoreKey ? document.getElementById(`quantity-${undoRestoreKey}`) : null;
    if (undoRestoreKey) {
      undoButton.removeAttribute('aria-disabled');
      undo.hidden = !lastRemoval;
      undoRestoreKey = null;
    }
    const focusTarget = focusedId ? document.getElementById(focusedId) : null;
    if (restoredInput && (focusedId === undoButton.id || focusedId === retry.id)) {
      restoredInput.focus({ preventScroll: true });
    } else if (focusTarget && !focusTarget.disabled && !focusTarget.closest('[hidden]')) {
      focusTarget.focus({ preventScroll: true });
    } else if (focusedBook && !content.querySelector(`[data-book-id="${focusedBook}"]`) && !undo.hidden) {
      undoButton.focus({ preventScroll: true });
    } else if (focusedBook) {
      document.getElementById(`quantity-${focusedBook}`)?.focus({ preventScroll: true });
    }
    setStatus(errors.length ? errors.join(' ') : 'Coșul a fost actualizat.', errors.length ? 'error' : 'saved');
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
    const previousForm = latestPage?.querySelector(`.cart-quantity-form[data-book-id="${key}"]`);
    if (previousForm) job.restoreQuantity = Number(previousForm.dataset.savedQuantity);
    running = true;
    setStatus('Se actualizează coșul…', 'saving');
    content.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(job.url, { method: 'POST', body: job.body, credentials: 'same-origin' });
      if (!response.ok) throw new Error('Cart request failed');
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (!page.querySelector('#cart-content')) throw new Error('Invalid cart response');
      latestPage = page;
      page.querySelectorAll('.notice.error, .notice.warning').forEach(notice => errors.push(notice.textContent.trim()));
      if (Number(job.body.get('quantity')) === 0 && !page.querySelector(`[data-book-id="${key}"]`)) {
        lastRemoval = { ...job, key };
        undoLabel.textContent = `„${job.title}” a fost eliminată din coș.`;
        undo.hidden = false;
      } else if (lastRemoval?.key === key && page.querySelector(`[data-book-id="${key}"]`)) {
        lastRemoval = null;
        if (!undoRestoreKey) undo.hidden = true;
      }
    } catch {
      // Cantitățile sunt absolute: reîncercarea nu dublează produsele.
      if (!queue.has(key)) queue.set(key, job);
      failed = true;
      checkoutUrl = null;
      setStatus('Modificările nu au putut fi confirmate. Verifică legătura și reîncearcă actualizarea.', 'error');
      retry.hidden = false;
      if (document.activeElement === undoButton) retry.focus({ preventScroll: true });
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
      const input = form.querySelector('input[type="number"]');
      setStatus(Number(input.max) === 0 ? 'Cartea nu mai este disponibilă. Folosește „Elimină” pentru a continua.' : `Cantitatea introdusă nu este validă. Alege între 0 și ${input.max} exemplare.`, 'error');
      if (!pending()) content.removeAttribute('aria-busy');
      return;
    }
    queue.set(key, { url: form.action, body: new FormData(form), title: form.dataset.bookTitle, restoreQuantity: Number(form.dataset.savedQuantity) });
    drain();
  }

  function schedule(input) {
    const form = input.form;
    const key = form.dataset.bookId;
    clearTimeout(timers.get(key)?.timer);
    timers.set(key, { form, timer: setTimeout(() => enqueue(form), 500) });
    updateControls();
    setStatus(failed ? 'Modificările așteaptă salvarea. Apasă „Reîncearcă salvarea”.' : 'Se actualizează coșul…', failed ? 'error' : 'saving');
  }

  content.addEventListener('input', event => {
    const input = event.target.closest('input[type="number"][name="quantity"]');
    if (input) schedule(input);
  });

  content.addEventListener('submit', event => {
    const form = event.target.closest('[data-cart-form]');
    if (!form) return;
    event.preventDefault();
    enqueue(form);
  });

  content.addEventListener('click', event => {
    const step = event.target.closest('[data-quantity-step]');
    if (step) {
      event.preventDefault();
      if (step.disabled) return;
      const input = step.closest('form').querySelector('input[name="quantity"]');
      const value = Number(input.value);
      input.value = String(Math.min(Number(input.max), Math.max(1, (Number.isInteger(value) ? value : 1) + Number(step.dataset.quantityStep))));
      schedule(input);
      return;
    }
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

  undoButton.addEventListener('click', () => {
    if (!lastRemoval || undoRestoreKey || failed) return;
    const body = new FormData();
    for (const [key, value] of lastRemoval.body.entries()) body.append(key, value);
    body.set('quantity', String(lastRemoval.restoreQuantity));
    queue.set(lastRemoval.key, { ...lastRemoval, body });
    undoRestoreKey = lastRemoval.key;
    undoButton.setAttribute('aria-disabled', 'true');
    drain();
  });
  status.hidden = false;
  setStatus('Cantitățile se salvează automat.');
  updateControls();
})();
