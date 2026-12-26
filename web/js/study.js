import { api, esc, play, definitionHtml, exampleHtml } from './api.js';
import { t } from './i18n.js';
import { state, current, toast, fail } from './state.js';
import * as spelling from './spelling.js';
import { closeClues } from './clues.js';

const card = document.getElementById('card');
const actions = document.getElementById('actions');
const tagBar = document.getElementById('tagBar');
const effectiveMode = () => (state.cluster ? 'deck' : state.settings.mode);
export const isHighLoad = () => effectiveMode() === 'review_high'
  || (effectiveMode() === 'favorites' && state.settings.fav_load === 'high');

export async function load() {
  const q = new URLSearchParams({
    mode: effectiveMode(), fav_load: state.settings.fav_load,
    source: state.cluster || state.source,
  });
  try {
    const { cards } = await api(`/api/session?${q}`);
    Object.assign(state, { queue: cards, done: 0, total: cards.length, history: [] });
    state.newSeen = [];
    showFront();
  } catch (e) { fail(e); }
}

export function showFront() {
  state.flipped = false;
  state.showZh = false;
  spelling.stop();
  closeClues();
  tagBar.hidden = true;
  const w = current();
  counter();
  if (!w) return renderEnd();
  if (isHighLoad()) startSpelling();
  else {
    render();
    play(w.word);
  }
}

function startSpelling() {
  spelling.start(current().word, () => flip());
  render();
  play(current().word);
}

export function toggleSpelling() {
  if (!current()) return;
  if (state.spelling && !state.flipped) { spelling.stop(); render(); return; }
  state.flipped = false;
  startSpelling();
}

export function flip() {
  if (!current() || state.flipped) return;
  if (state.spelling) {
    state.suggested = spelling.suggestedGrade();
    document.getElementById('spellInput').blur();
  }
  state.flipped = true;
  render();
  play(current().word);
}

export function submit() { // Space / Enter
  if (!current()) return;
  if (state.flipped) {
    if (state.spelling) grade(state.suggested);
    return;
  }
  if (state.spelling && !spelling.complete() && !spelling.confirmGiveUp()) return;
  flip();
}

export function toggleZh() {
  state.showZh = !state.showZh;
  card.querySelector('.zh-wrap')?.classList.toggle('show', state.showZh);
}

export function render() {
  const w = current();
  if (!w) return renderEnd();
  const corner = `<div class="corner">
    <button class="icon" data-act="replay" title="${t('replay')} (R)">🔊</button>
    <button class="icon" data-act="star" title="${t('star')} (F)">${w.is_starred ? '⭐' : '☆'}</button></div>
    <div class="corner-left">${esc(t(effectiveMode()))}${w.source_tag ? ' · ' + esc(w.source_tag) : ''}</div>`;
  const spellBlock = state.spelling ? spelling.boxes() : '';
  if (!state.flipped) {
    card.innerHTML = corner + (state.spelling
      ? `<p class="definition">${definitionHtml(w, true)}</p>${spellBlock}<p class="meta">${t('typeHint')}</p>`
      : `<h1 class="word">${esc(w.word)}</h1><p class="phonetic">${esc(w.phonetic)}</p>`);
  } else {
    card.innerHTML = corner + `<h1 class="word">${esc(w.word)}</h1>
      <p class="phonetic">${esc(w.phonetic)}</p>${spellBlock}
      <p class="definition">${definitionHtml(w)}</p>
      <div class="chips">${w.synonyms.slice(0, 4).map((s) =>
    `<span class="chip accent" title="${esc(s.note)}">${esc(s.word)}</span>`).join('')}</div>
      <ul class="examples">${w.examples.slice(-3).map((x) => `<li>${exampleHtml(w.word, x)}</li>`).join('')}</ul>
      ${w.zh_definition ? `<div class="zh-wrap ${state.showZh ? 'show' : ''}" data-label="${esc(t('zhHint'))}">
        <div class="zh">${esc(w.zh_definition)}</div></div>` : ''}`;
  }
  const btn = (act, label, key, cls = '') =>
    `<button data-act="${act}" class="${cls}">${label} <kbd>${key}</kbd></button>`;
  const mod = state.spelling && !state.flipped ? 'Ctrl+' : '';
  const s = (g) => (state.flipped && state.spelling && state.suggested === g ? 'suggested' : '');
  actions.innerHTML = (state.flipped
    ? btn('g1', t('again'), '1', s(1)) + btn('g2', t('hard'), '2', s(2)) + btn('g3', t('good'), '3', s(3))
    : btn('flip', t('flip'), 'Space', 'primary') + (state.spelling ? btn('hint', t('hint'), `${mod}H`) : ''))
    + btn('spell', state.spelling && !state.flipped ? t('recognise') : t('spell'), `${mod}S`)
    + btn('clues', t('clues'), `${mod}L`) + btn('master', t('mastered'), 'Del')
    + btn('undo', t('undo'), `${mod}Z`);
}

function renderEnd() {
  spelling.stop();
  const finished = state.done > 0;
  card.innerHTML = `<h1 class="word">${t(finished ? 'doneTitle' : 'emptyTitle')}</h1>
    <p class="definition">${finished ? `${state.done} / ${state.total}` : t('emptyBody')}</p>`;
  actions.innerHTML = `<button class="primary" data-act="restart">${t('restart')}</button>`
    + (state.history.length ? `<button data-act="undo">${t('undo')} <kbd>Z</kbd></button>` : '');
}

export const counter = () => {
  document.getElementById('counter').textContent = `${state.done} / ${state.total}`;
};

const snapshot = () => ({
  queue: structuredClone(state.queue), done: state.done, total: state.total,
  newSeen: [...state.newSeen],
});

async function act(path, body, advance) {
  if (state.busy || !current()) return;
  state.busy = true;
  const before = snapshot();
  try {
    const { review_id } = await api(path, body);
    state.history.push({ ...before, review_id });
    advance();
    showFront();
  } catch (e) { fail(e); } finally { state.busy = false; }
}

export function grade(g) {
  if (!state.flipped || !current()) return;
  const w = current();
  act('/api/grade', { id: w.id, grade: g, relearn: !!w.seen }, () => {
    state.queue.shift();
    w.seen = true;
    w.streak = g === 3 ? (w.streak || 0) + 1 : 0;
    // High load needs two correct in a row; otherwise only "Again" returns.
    const repeat = isHighLoad() ? w.streak < 2 : g === 1;
    if (repeat) {
      const gap = 3 + Math.floor(Math.random() * 3);
      state.queue.splice(Math.min(gap, state.queue.length), 0, w);
    } else {
      state.done += 1;
    }
    reinforce(w);
  });
}

// New Words First: after every 15 new cards, bring back 2-3 of them.
function reinforce(w) {
  if (effectiveMode() !== 'new_first' || w.status !== 'new' || w.counted) return;
  w.counted = true;
  state.newSeen.push(w);
  if (state.newSeen.length < 15) return;
  const pool = state.newSeen.filter((x) => !state.queue.includes(x))
    .sort(() => Math.random() - 0.5).slice(0, 3);
  state.queue.unshift(...pool);
  state.total += pool.length;
  state.newSeen = [];
}

export function master() {
  const w = current();
  if (!w) return;
  act('/api/master', { id: w.id }, () => {
    state.queue = state.queue.filter((x) => x.id !== w.id);
    state.done += 1;
    toast(`${w.word} ${t('masteredToast')}`);
  });
}

export async function undo() {
  const last = state.history.at(-1);
  if (!last) return toast(t('nothingUndo'));
  if (state.busy) return;
  state.busy = true;
  try {
    await api('/api/undo', { review_id: last.review_id });
    state.history.pop();
    const { queue, done, total, newSeen } = last;
    Object.assign(state, { queue, done, total, newSeen });
    showFront();
  } catch (e) { fail(e); } finally { state.busy = false; }
}

export async function toggleStar() {
  const w = current();
  if (!w) return;
  try {
    const { word } = await api('/api/star', { id: w.id, starred: !w.is_starred });
    w.is_starred = word.is_starred;
    w.tags = word.tags;
    card.querySelector('[data-act="star"]').textContent = w.is_starred ? '⭐' : '☆';
    tagBar.hidden = !w.is_starred;
    drawTags(w);
  } catch (e) { fail(e); }
}

function drawTags(w) {
  tagBar.innerHTML = ['#Writing', '#Listening', '#Speaking', '#Reading'].map((tag) =>
    `<button class="chip ${w.tags.includes(tag) ? 'accent' : ''}" data-tag="${tag}">${tag}</button>`).join('');
}
tagBar.addEventListener('click', async (e) => {
  const tag = e.target.dataset.tag;
  if (!tag || !current()) return;
  try {
    const { word } = await api('/api/star', { id: current().id, tag });
    current().tags = word.tags;
    drawTags(current());
    if (state.spelling && !state.flipped) spelling.focus();
  } catch (err) { fail(err); }
});

export function studyNext(word) {
  state.queue = state.queue.filter((x) => x.id !== word.id);
  state.queue.splice(Math.min(1, state.queue.length), 0, word);
  state.total = state.done + new Set(state.queue.map((x) => x.id)).size;
  if (state.queue.length === 1) showFront();
  else counter();
  toast(`${word.word}: ${t('studyNow')}`);
}

export function replay() { if (current()) play(current().word); }
