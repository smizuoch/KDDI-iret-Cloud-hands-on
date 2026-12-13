const form = document.querySelector('#catalog');
const results = document.querySelector('#results');
const problem = document.querySelector('#problem');
const budget = form.elements.budget;
const limit = form.elements.limit;
const presets = form.querySelectorAll('[data-budget]');
const expand = document.querySelector('#expand');
const mobile = matchMedia('(max-width: 800px)');

function toggleFilters(open) {
  document.querySelector('#choices').hidden = !open;
  expand.setAttribute('aria-expanded', String(open));
}

expand.addEventListener('click', () => toggleFilters(expand.getAttribute('aria-expanded') !== 'true'));
mobile.addEventListener('change', () => toggleFilters(!mobile.matches));
toggleFilters(!mobile.matches);

function updateLabels() {
  for (const slider of [budget, limit]) {
    const ratio = (slider.valueAsNumber - slider.min) / (slider.max - slider.min);
    slider.style.setProperty('--fill', (100 * ratio) + '%');
  }
  const amount = budget.value === budget.max ? '指定なし' : budget.valueAsNumber.toLocaleString('ja-JP') + '円';
  document.querySelector('#budget-label').value = amount;
  budget.setAttribute('aria-valuetext', amount);
  document.querySelector('#limit-label').value = limit.value + '件';
  for (const preset of presets) {
    preset.setAttribute('aria-pressed', String(preset.dataset.budget === budget.value));
  }
}

function searchURL() {
  const url = new URL(form.action);
  const params = new URLSearchParams(new FormData(form));
  if (budget.value === budget.max) params.delete('budget');
  if (!params.get('category')) params.delete('category');
  if (!params.get('wrap')) params.delete('wrap');
  url.search = params;
  return url;
}

let timer;
let current;
function scheduleSearch() {
  updateLabels();
  clearTimeout(timer);
  current?.abort();
  // 条件変更直後に古い候補を選べないようにする。
  results.setAttribute('aria-busy', 'true');
  problem.hidden = true;
  timer = setTimeout(refresh, 70);
}

async function refresh() {
  const url = searchURL();
  const controller = new AbortController();
  current = controller;
  try {
    const response = await fetch(url.href + '&fragment=results', {signal: controller.signal});
    if (!response.ok) throw new Error('Search failed');
    const html = await response.text();
    if (controller.signal.aborted) return;
    results.innerHTML = html;
    document.querySelector('#summary').textContent = results.querySelector('.cards').dataset.summary;
    history.replaceState(null, '', url);
  } catch (error) {
    if (controller.signal.aborted) return;
    results.replaceChildren();
    document.querySelector('#summary').textContent = '';
    problem.hidden = false;
  } finally {
    if (!controller.signal.aborted) results.removeAttribute('aria-busy');
  }
}

for (const preset of presets) {
  preset.addEventListener('click', () => {
    budget.value = budget.value === preset.dataset.budget ? budget.max : preset.dataset.budget;
    scheduleSearch();
  });
}
form.addEventListener('input', scheduleSearch);
form.addEventListener('submit', event => {
  event.preventDefault();
  scheduleSearch();
});
updateLabels();
