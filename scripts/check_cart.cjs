const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { parseHTML, DOMParser, HTMLInputElement, HTMLElement, Event } = require('linkedom');
const base = process.env.TEST_BASE_URL || 'http://127.0.0.1:8000';
const cookies = new Map();
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
let active = 0, maxActive = 0, postCount = 0, failNext = false;
async function http(url, options = {}) {
  url = new URL(url, base).href;
  for (let redirects = 0; redirects < 5; redirects++) {
    const response = await fetch(url, { ...options, redirect: 'manual', headers: { ...options.headers, Cookie: [...cookies].map(([key, value]) => `${key}=${value}`).join('; ') } });
    for (const cookie of response.headers.getSetCookie()) {
      const part = cookie.split(';')[0]; const index = part.indexOf('=');
      cookies.set(part.slice(0, index), part.slice(index + 1));
    }
    if (![301, 302, 303].includes(response.status)) return response;
    url = new URL(response.headers.get('location'), url).href;
    options = { method: 'GET' };
  }
  throw new Error('Too many redirects');
}
class BrowserFormData extends URLSearchParams {
  constructor(form) {
    super();
    if (!form) return;
    for (const input of form.querySelectorAll('input[name]')) this.append(input.name, input.value);
  }
}
Object.defineProperty(HTMLInputElement.prototype, 'form', { configurable: true, get() { return this.closest('form'); } });
Object.defineProperty(HTMLInputElement.prototype, 'max', { configurable: true, get() { return this.getAttribute('max'); } });
Object.defineProperty(HTMLElement.prototype, 'action', { configurable: true, get() { return new URL(this.getAttribute('action'), base).href; } });
HTMLInputElement.prototype.checkValidity = function () {
  return /^\d+$/.test(this.value) && Number(this.value) >= Number(this.getAttribute('min')) && Number(this.value) <= Number(this.getAttribute('max'));
};
HTMLInputElement.prototype.reportValidity = HTMLInputElement.prototype.checkValidity;
HTMLElement.prototype.checkValidity = function () { return [...this.querySelectorAll('input[type="number"]')].every(input => input.checkValidity()); };
HTMLElement.prototype.reportValidity = HTMLElement.prototype.checkValidity;
async function waitFor(test, label) {
  for (let i = 0; i < 160; i++) { if (test()) return; await pause(30); }
  throw new Error('Timed out: ' + label);
}
(async () => {
  let ready = false;
  for (let attempt = 0; attempt < 30; attempt++) {
    try { if ((await http('/')).status === 200) { ready = true; break; } } catch {}
    await pause(200);
  }
  assert(ready, 'Start the local Django server with demo books before running this check.');
  const catalog = parseHTML(await (await http('/carti/')).text()).document;
  const forms = [...catalog.querySelectorAll('.book-card form')].slice(0, 2);
  assert.equal(forms.length, 2);
  // Real browsers expose input[name=action] as form.action, shadowing the URL.
  for (const form of forms) {
    Object.defineProperty(form, 'action', { value: form.querySelector('input[name="action"]') });
  }
  const addScript = catalog.querySelector('script[src*="add-cart.js"]').getAttribute('src');
  assert.equal(await (await http(addScript)).text(), fs.readFileSync('static/add-cart.js', 'utf8'));
  let addRequests = 0, failAdd = false, addDestination = null;
  const fetchAdd = async (url, options) => {
    addRequests++;
    await pause(40);
    if (failAdd) { failAdd = false; throw new Error('Simulated lost connection'); }
    return http(url, options);
  };
  vm.runInNewContext(fs.readFileSync('static/add-cart.js', 'utf8'), {
    document: catalog, DOMParser, FormData: BrowserFormData, fetch: fetchAdd,
    window: { fetch: fetchAdd, FormData: BrowserFormData, DOMParser, location: { assign: url => { addDestination = url; } } }
  });
  const submitAdd = form => {
    const event = new Event('submit', { bubbles: true, cancelable: true });
    form.dispatchEvent(event);
    assert(event.defaultPrevented, 'Adding should not navigate away');
  };
  const addMessage = catalog.querySelector('[data-add-cart-message]');
  submitAdd(forms[0]);
  submitAdd(forms[1]);
  await waitFor(() => !forms[0].hasAttribute('aria-busy'), 'first addition');
  assert.equal(addRequests, 1, 'Suppress duplicate submissions while the session is being saved');
  assert(addMessage.textContent.includes(forms[0].dataset.bookTitle));
  assert.equal(catalog.querySelector('.cart-link span').textContent, '1');
  submitAdd(forms[1]);
  await waitFor(() => !forms[1].hasAttribute('aria-busy'), 'second addition');
  assert.equal(catalog.querySelector('.cart-link span').textContent, '2');
  const invalidQuantity = catalog.createElement('input');
  invalidQuantity.type = 'hidden'; invalidQuantity.name = 'quantity'; invalidQuantity.value = '99';
  forms[0].append(invalidQuantity);
  submitAdd(forms[0]);
  await waitFor(() => !forms[0].hasAttribute('aria-busy'), 'rejected addition');
  assert(addMessage.textContent.includes('stocul disponibil'));
  assert.equal(catalog.querySelector('.cart-link span').textContent, '2');
  invalidQuantity.remove();
  failAdd = true;
  const beforeFailure = addRequests;
  submitAdd(forms[0]);
  await waitFor(() => !forms[0].hasAttribute('aria-busy'), 'failed addition');
  assert(addMessage.textContent.includes('Verifică mai întâi coșul'));
  assert.equal(addRequests, beforeFailure + 1, 'Never retry an uncertain addition automatically');
  assert(!forms[0].querySelector('button').disabled);
  assert.equal(addDestination, null);
  catalog.querySelector('#add-cart-feedback button').dispatchEvent(new Event('click', { bubbles: true }));
  assert(catalog.querySelector('#add-cart-feedback').hidden);
  const {document} = parseHTML(await (await http('/cos/')).text());
  const scriptUrl = document.querySelector('script[src*="/cart.js"]').getAttribute('src');
  assert(scriptUrl.includes('?v='));
  assert.equal(await (await http(scriptUrl)).text(), fs.readFileSync('static/cart.js', 'utf8'));
  const stylesheetUrl = document.querySelector('link[href*="cart.css"]').getAttribute('href');
  assert.equal((await http(stylesheetUrl)).status, 200);
  let destination = null;
  const fetchCart = async (url, options) => {
    postCount++;
    if (failNext) { failNext = false; throw new Error('Simulated lost connection'); }
    active++; maxActive = Math.max(maxActive, active);
    try { await pause(80); return await http(url, options); } finally { active--; }
  };
  const context = { document, DOMParser, FormData: BrowserFormData, fetch: fetchCart, Map, setTimeout, clearTimeout,
                    window: { fetch: fetchCart, FormData: BrowserFormData, location: {assign: url => { destination = url; }} } };
  vm.runInNewContext(fs.readFileSync('static/cart.js', 'utf8'), context);
  // Linkedom does not implement document.activeElement. Model focus explicitly
  // so replacing a focused node exercises the same restoration path.
  let focused = null;
  Object.defineProperty(document, 'activeElement', { get: () => focused?.isConnected ? focused : document.body });
  HTMLElement.prototype.focus = function () { focused = this; };
  const root = document.querySelector('#cart-content');
  const status = document.querySelector('#cart-status');
  const ids = [...root.querySelectorAll('input[type="number"]')].map(input => input.id);
  const edit = (index, value) => { const input = document.getElementById(ids[index]); input.value = String(value); input.dispatchEvent(new Event('input', {bubbles: true})); };
  const settled = () => !root.hasAttribute('aria-busy') && status.textContent === 'Coșul a fost actualizat.';
  const manualButtons = [...root.querySelectorAll('button')].filter(button => button.textContent.trim() === 'Actualizează');
  assert.equal(manualButtons.length, 2);
  assert(manualButtons.every(button => button.closest('noscript')));
  const firstPlus = document.getElementById(ids[0]).form.querySelector('[data-quantity-step="1"]');
  const firstMinus = document.getElementById(ids[0]).form.querySelector('[data-quantity-step="-1"]');
  assert(firstMinus.disabled);
  assert(!firstPlus.hidden);
  firstPlus.dispatchEvent(new Event('click', {bubbles: true, cancelable: true}));
  await pause(60);
  firstPlus.dispatchEvent(new Event('click', {bubbles: true, cancelable: true}));
  await waitFor(settled, 'debounced quantity update');
  assert.equal(postCount, 1);
  assert.equal(document.getElementById(ids[0]).value, '3');
  assert.equal(document.querySelector('.cart-link span').textContent, '4');
  edit(0, 2); edit(1, 3);
  root.querySelector('[data-cart-checkout]').focus();
  await waitFor(settled, 'two-row updates');
  assert.equal(document.getElementById(ids[0]).value, '2');
  assert.equal(document.getElementById(ids[1]).value, '3');
  assert.equal(document.querySelector('.cart-link span').textContent, '5');
  assert.equal(maxActive, 1);
  assert(document.activeElement === root.querySelector('[data-cart-checkout]'), 'Retain checkout focus through autosave');
  const cappedInput = document.getElementById(ids[0]);
  edit(0, Number(cappedInput.max));
  const cappedPlus = cappedInput.form.querySelector('[data-quantity-step="1"]');
  assert(cappedPlus.disabled);
  cappedPlus.dispatchEvent(new Event('click', {bubbles: true, cancelable: true}));
  assert.equal(Number(cappedInput.value), Number(cappedInput.max));
  edit(0, 2);
  await waitFor(settled, 'return to two copies');
  // Simulează un formular cu un stoc vechi: serverul rămâne autoritatea finală.
  document.getElementById(ids[0]).setAttribute('max', '99');
  edit(0, 99);
  await waitFor(() => status.textContent.includes('stocul disponibil'), 'server stock rejection');
  assert.equal(document.getElementById(ids[0]).value, '2');
  const removeForm = document.getElementById(ids[0]).closest('.cart-item').querySelector('.cart-item-info form');
  removeForm.querySelector('button').focus();
  removeForm.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
  await waitFor(settled, 'remove one title');
  assert.equal(document.getElementById(ids[0]), null);
  assert(!document.querySelector('#cart-undo').hidden);
  assert(document.activeElement === document.querySelector('#cart-undo-button'), 'Move focus from removed book to Undo');
  document.querySelector('#cart-undo-button').dispatchEvent(new Event('click', {bubbles: true}));
  await waitFor(settled, 'undo removal');
  assert.equal(document.getElementById(ids[0]).value, '2');
  assert(document.activeElement === document.getElementById(ids[0]), 'Restore focus to quantity after Undo');
  failNext = true; edit(0, 1);
  await waitFor(() => !document.querySelector('#cart-retry').hidden, 'network error');
  document.querySelector('#cart-retry').dispatchEvent(new Event('click', {bubbles: true}));
  await waitFor(settled, 'retry');
  assert.equal(document.getElementById(ids[0]).value, '1');
  edit(0, 2);
  const checkout = root.querySelector('[data-cart-checkout]');
  const click = new Event('click', {bubbles: true, cancelable: true});
  checkout.dispatchEvent(click);
  assert(click.defaultPrevented);
  assert.equal(destination, null);
  await waitFor(() => destination !== null, 'checkout waits for save');
  assert(destination.endsWith('/comanda/'));
  assert.equal(document.getElementById(ids[0]).value, '2');
  destination = null;
  const beforeInvalid = postCount;
  edit(0, 100);
  await waitFor(() => status.textContent.includes('nu este validă'), 'client quantity validation');
  assert.equal(postCount, beforeInvalid);
  const invalidClick = new Event('click', {bubbles: true, cancelable: true});
  root.querySelector('[data-cart-checkout]').dispatchEvent(invalidClick);
  assert(invalidClick.defaultPrevented);
  assert.equal(destination, null);
  edit(0, 0); edit(1, 0);
  await waitFor(settled, 'remove final products');
  assert.equal(root.querySelectorAll('.cart-item').length, 0);
  assert(root.textContent.includes('Coșul este gol'));
  assert.equal(document.querySelector('.cart-link span').textContent, '0');
  assert.equal(root.querySelector('.cart-summary'), null);
  document.querySelector('#cart-undo-button').dispatchEvent(new Event('click', {bubbles: true}));
  await waitFor(settled, 'undo last item from empty cart');
  assert.equal(root.querySelectorAll('.cart-item').length, 1);
  assert(root.querySelector('.cart-summary'));
  assert.equal(document.getElementById(ids[1]).value, '3');
  console.log('Cart DOM + HTTP checks passed: addition without navigation, header count, duplicate prevention, stock/network errors, stepper limits, debounce, removal/undo, retry and checkout timing.');
})().catch(error => { console.error(error); process.exitCode = 1; });
