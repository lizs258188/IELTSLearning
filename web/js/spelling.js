import { esc } from './api.js';
import { t } from './i18n.js';
import { state, toast } from './state.js';

const input = document.getElementById('spellInput');
const isLetter = (c) => /[a-z]/.test(c);
let onComplete = () => {};

export function start(word, complete) {
  onComplete = complete;
  state.spelling = { word, pos: 0, errors: 0, hints: 0, hinted: new Set(), wrong: '', armed: false };
  skip();
  focus();
}
export function stop() { state.spelling = null; input.value = ''; input.blur(); }
export const focus = () => { input.value = ''; input.focus({ preventScroll: true }); };

// Spaces, hyphens and apostrophes are filled in automatically.
function skip() {
  const s = state.spelling;
  while (s.pos < s.word.length && !isLetter(s.word[s.pos])) s.pos += 1;
}
export const complete = () => state.spelling && state.spelling.pos >= state.spelling.word.length;

export function boxes() {
  const s = state.spelling;
  return `<div class="spell">${[...s.word].map((c, i) => {
    if (c === ' ') return '<span class="gap"></span>';
    if (!isLetter(c)) return `<span class="punct">${esc(c)}</span>`;
    if (i < s.pos) return `<span class="${s.hinted.has(i) ? 'hinted' : ''}">${c}</span>`;
    if (i === s.pos) return `<span class="next ${s.wrong ? 'wrong' : ''}">${esc(s.wrong)}</span>`;
    return '<span></span>';
  }).join('')}</div>`;
}

function redraw(shake) {
  const el = document.querySelector('#card .spell');
  if (!el) return;
  el.outerHTML = boxes();
  if (shake) document.querySelector('#card .spell').classList.add('shake');
}

function type(ch) {
  const s = state.spelling;
  if (!s || complete()) return;
  s.armed = false;
  if (ch === s.word[s.pos]) {
    s.pos += 1;
    s.wrong = '';
    skip();
    redraw(false);
    if (complete()) onComplete();
  } else {
    s.errors += 1;
    s.wrong = ch;
    redraw(true);
  }
}

export function hint() {
  const s = state.spelling;
  if (!s || complete()) return;
  s.hints += 1;
  s.hinted.add(s.pos);
  s.wrong = '';
  s.pos += 1;
  skip();
  redraw(false);
  if (complete()) onComplete();
}

// Space/Enter on an unfinished word needs a second press, to avoid accidents.
export function confirmGiveUp() {
  const s = state.spelling;
  if (s.armed) return true;
  s.armed = true;
  redraw(true);
  toast(t('giveUp'));
  return false;
}

export const suggestedGrade = () => {
  const s = state.spelling;
  if (!complete()) return 1;
  if (s.hints >= s.word.replace(/[^a-z]/g, '').length) return 1;
  return s.hints || s.errors ? 2 : 3;
};

input.addEventListener('input', () => {
  const text = input.value.toLowerCase();
  input.value = '';
  for (const ch of text) if (isLetter(ch)) type(ch);
});
input.addEventListener('compositionstart', () => toast(t('ime')));
