import { api } from './api.js';
import { t, setLang } from './i18n.js';
import { state, toast, fail } from './state.js';
import * as study from './study.js';
import * as spelling from './spelling.js';
import * as clues from './clues.js';
import * as sidebar from './sidebar.js';
import * as modals from './modals.js';
import { install } from './keyboard.js';

const $ = (id) => document.getElementById(id);
const MODES = ['balanced', 'new_first', 'review_low', 'review_high', 'favorites'];

function applySettings() {
  const s = state.settings;
  document.documentElement.dataset.theme = s.theme;
  setLang(s.lang);
  $('langBtn').textContent = s.lang === 'zh' ? 'EN' : '中文';
  $('modeSelect').innerHTML = MODES.map((m) => `<option value="${m}">${t(m)}</option>`).join('');
  $('modeSelect').value = s.mode;
  $('favLoad').innerHTML = ['all', 'low', 'high'].map((m) => `<option value="${m}">${t(m)}</option>`).join('');
  $('favLoad').value = s.fav_load;
  $('favLoad').hidden = s.mode !== 'favorites';
}

async function save(changes) {
  try {
    const before = state.settings;
    state.settings = await api('/api/settings', changes);
    applySettings();
    if (before.timer_mode !== state.settings.timer_mode) resetTimer();
  } catch (e) { fail(e); }
}

function refocus() {
  if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
  if (state.spelling && !state.flipped) spelling.focus();
}

async function setMode(mode) {
  state.cluster = '';
  await save({ mode });
  refocus();
  await study.load();
}

/* Timer */
const timer = { seconds: 0, running: true };
const POMODORO = 25 * 60;
function drawTimer() {
  const pomodoro = state.settings.timer_mode === 'pomodoro';
  const n = pomodoro ? Math.max(0, POMODORO - timer.seconds) : timer.seconds;
  $('timer').textContent = `${timer.running ? '' : '⏸ '}${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
  $('timer').classList.toggle('done', pomodoro && n === 0);
}
function resetTimer() { timer.seconds = 0; timer.running = true; drawTimer(); }
let last = Date.now();
setInterval(() => {
  const step = Math.floor((Date.now() - last) / 1000);
  if (step < 1) return;
  last += step * 1000;
  if (timer.running) { timer.seconds += step; drawTimer(); }
}, 250);
$('timer').onclick = () => {
  if (state.settings.timer_mode === 'pomodoro' && timer.seconds >= POMODORO) resetTimer();
  else { timer.running = !timer.running; drawTimer(); }
  refocus();
};

/* Wiring */
const toggleSidebar = () => {
  document.body.classList.toggle('side-open');
  sidebar.refresh();
  refocus();
};
const actions = {
  submit: study.submit, g1: () => study.grade(1), g2: () => study.grade(2), g3: () => study.grade(3),
  flip: study.submit, replay: study.replay, spell: study.toggleSpelling, hint: spelling.hint,
  zh: study.toggleZh, star: study.toggleStar, undo: study.undo, master: study.master,
  restart: () => { state.cluster = ''; study.load(); },
  clues: () => clues.toggleClues(),
  guide: () => modals.toggle('guide'),
  modalOpen: modals.isOpen,
  cycle: () => setMode(MODES[(MODES.indexOf(state.settings.mode) + 1) % MODES.length]),
  escape: () => {
    if (modals.isOpen()) return modals.close();
    if (!$('clues').hidden) { clues.closeClues(); return refocus(); }
    if (!$('tagBar').hidden) { $('tagBar').hidden = true; return refocus(); }
    if (document.body.classList.contains('side-open')) return toggleSidebar();
    api('/api/window/hide', {}).catch(fail);
  },
};
install(actions);
document.addEventListener('click', (e) => {
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act) { actions[act](); return refocus(); }
  const open = e.target.closest('[data-open]')?.dataset.open;
  if (open) { document.activeElement.blur(); return modals.open(open); }
  if (e.target.closest('.themeBtn')) {
    save({ theme: state.settings.theme === 'dark' ? 'light' : 'dark' }).then(refocus);
  }
  if (e.target.closest('.spell')) spelling.focus();
});
$('menuBtn').onclick = toggleSidebar;
$('langBtn').onclick = async () => {
  await save({ lang: state.settings.lang === 'zh' ? 'en' : 'zh' });
  clues.closeClues();
  study.render();
  sidebar.refresh();
  modals.reopen();
  refocus();
};
$('modeSelect').onchange = (e) => setMode(e.target.value);
$('favLoad').onchange = async (e) => { await save({ fav_load: e.target.value }); refocus(); study.load(); };
$('sourceFilter').onchange = (e) => { state.source = e.target.value; state.cluster = ''; refocus(); study.load(); };
$('modalClose').onclick = modals.close;
$('modal').addEventListener('mousedown', (e) => { if (e.target.id === 'modal') modals.close(); });

modals.setup({
  onClose: refocus, save, resetTimer,
  onImported: () => { sidebar.refresh(); study.load(); },
});
clues.setup({
  onStudy: (w) => study.studyNext(w),
  onCluster: (tag) => { state.cluster = tag; study.load(); },
});
sidebar.setup((w) => { if (w && w.en_definition && w.status !== 'mastered') study.studyNext(w); });

/* Background status and agent notifications */
let lastEvent = null;
let warnedVoice = false;
async function poll() {
  try {
    const a = await api('/api/audio/status');
    $('audioStatus').textContent = `${t('audio')}: ${a.cached}/${a.total}${a.offline ? ` (${t('offline')})` : ''}`;
    if (a.voice && !warnedVoice && !/hazel|george|susan|great britain|united kingdom/i.test(a.voice)) {
      warnedVoice = true;
      $('banner').textContent = t('voiceWarn') + a.voice;
      $('banner').hidden = false;
    }
    const r = await api(`/api/events?since=${lastEvent ?? 0}`);
    if (lastEvent !== null || r.events.some((e) => e.kind === 'error')) {
      for (const e of r.events) {
        if (lastEvent === null && e.kind !== 'error') continue;
        if (e.kind === 'import') {
          if (e.new) toast(`+${e.new} ${t('imported')}`);
          else toast(`${e.updated} ${t('updated')}`);
          sidebar.refresh();
        } else if (e.kind === 'queued') toast(`${e.word} ${t('queued')}`);
        else toast(e.message);
      }
    }
    lastEvent = r.last;
  } catch { /* server restarting */ }
  setTimeout(poll, 3000);
}

(async () => {
  try { state.settings = await api('/api/settings'); } catch (e) { fail(e); }
  applySettings();
  drawTimer();
  await study.load();
  poll();
})();
