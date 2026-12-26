import { api, esc, play, definitionHtml } from './api.js';
import { t, setLang } from './i18n.js';

const q = document.getElementById('q');
const results = document.getElementById('results');
const detail = document.getElementById('detail');
const hint = document.getElementById('hint');
let words = [];
let sel = 0;
let seq = 0;
let spoken = '';
let speakTimer;

window.openSpotlight = async () => {
  try {
    const s = await api('/api/settings');
    document.documentElement.dataset.theme = s.theme;
    setLang(s.lang);
  } catch { /* keep defaults */ }
  q.placeholder = t('lookup');
  hint.textContent = t('spotHint');
  q.value = '';
  spoken = '';
  words = [];
  draw();
  q.focus();
};

function draw() {
  results.innerHTML = words.map((w, i) =>
    `<button data-i="${i}" class="chip ${i === sel ? 'sel' : ''}">${esc(w.word)}</button>`).join('');
  const w = words[sel];
  if (!w) {
    detail.innerHTML = q.value.trim() ? `<p>${t('noMatch')}</p>` : '';
    return;
  }
  detail.innerHTML = `<h2>${w.is_starred ? '⭐ ' : ''}${esc(w.word)} <span class="meta">${esc(w.phonetic)}</span></h2>
    <p>${definitionHtml(w)}</p><div class="chips">${w.synonyms.map((s) => `<span class="chip accent">${esc(s.word)}</span>`).join('')}</div>
    <p class="meta">${esc(w.zh_definition)}</p>`;
  clearTimeout(speakTimer); // wait until typing pauses
  speakTimer = setTimeout(() => {
    if (spoken !== w.word) { spoken = w.word; play(w.word); }
  }, 450);
}

q.addEventListener('input', async () => {
  const mine = ++seq;
  const r = await api(`/api/words/search?q=${encodeURIComponent(q.value)}`);
  if (mine !== seq) return;
  words = r.words;
  sel = 0;
  draw();
});

async function add(star) {
  const typed = q.value.trim().toLowerCase();
  if (!typed) return;
  // An exact or arrow-selected match wins; an unmatched word is added as typed.
  const chosen = words[sel] && (words[sel].word === typed || sel > 0) ? words[sel].word : typed;
  try {
    await api('/api/queue', { word: chosen, star });
    hint.textContent = `${chosen}: ${t(star ? 'starred' : 'queued')}`;
    words = (await api(`/api/words/search?q=${encodeURIComponent(chosen)}`)).words;
    sel = 0;
    draw();
  } catch (e) { hint.textContent = e.message; }
}

document.addEventListener('keydown', (e) => {
  if (e.isComposing) return;
  if (e.key === 'Escape') api('/api/window/hide_spotlight', {}).catch(() => {});
  else if (e.key === 'Enter') { e.preventDefault(); add(e.ctrlKey); }
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    if (!words.length) return;
    sel = (sel + (e.key === 'ArrowDown' ? 1 : words.length - 1)) % words.length;
    draw();
  } else if (e.ctrlKey && e.key.toLowerCase() === 'r') {
    e.preventDefault();
    if (words[sel]) play(words[sel].word);
  }
});
results.addEventListener('click', (e) => {
  if (e.target.dataset.i) { sel = +e.target.dataset.i; draw(); q.focus(); }
});
window.openSpotlight();
