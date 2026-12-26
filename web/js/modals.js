import { api, esc, apiToken } from './api.js';
import { t, getLang } from './i18n.js';
import { state, toast, fail, copyText } from './state.js';
import { renderGuide } from './guide.js';

const modal = document.getElementById('modal');
const body = document.getElementById('modalBody');
let openName = '';
let hooks = {};
export const setup = (h) => { hooks = h; };
export const isOpen = () => !modal.hidden;

export function close() {
  if (modal.hidden) return;
  modal.hidden = true;
  openName = '';
  hooks.onClose();
}

export function open(name) {
  openName = name;
  modal.hidden = false;
  document.getElementById('modalTitle').textContent =
    t({ import: 'importJson', export: 'export', guide: 'guide', settings: 'settings' }[name]);
  body.innerHTML = '';
  ({ import: importView, export: exportView, guide: () => renderGuide(body, getLang()), settings: settingsView })[name]();
}
export const toggle = (name) => (openName === name ? close() : open(name));
export const reopen = () => openName && open(openName);

function importView() {
  body.innerHTML = `<div class="row"><button id="copyPrompt">${t('copyPrompt')}</button></div>
    <textarea id="json" placeholder='${t('paste')}&#10;{"source_tag":"C18-T1-P2","words":[…]}'></textarea>
    <div class="row"><button id="preview" class="primary">${t('preview')}</button>
    <button id="confirm" hidden>${t('confirm')}</button></div><div id="diff"></div>`;
  const area = body.querySelector('#json');
  const confirm = body.querySelector('#confirm');
  const diff = body.querySelector('#diff');
  area.addEventListener('input', () => { confirm.hidden = true; diff.innerHTML = ''; });
  body.querySelector('#copyPrompt').onclick = () =>
    api('/api/prompt').then((r) => copyText(r.prompt)).catch(fail);
  body.querySelector('#preview').onclick = async () => {
    try {
      const r = await api('/api/words/preview', { text: area.value });
      const rows = [['pNew', r.new], ['pAppend', r.append], ['pSkip', r.skipped_mastered],
        ['pSame', r.unchanged], ['pErr', r.errors]];
      diff.innerHTML = `<table>${rows.map(([k, list]) =>
        `<tr><th>${t(k)} (${list.length})</th><td>${list.map(esc).join(', ')}</td></tr>`).join('')}</table>`;
      confirm.hidden = !(r.new.length || r.append.length);
    } catch (e) { diff.textContent = e.message; confirm.hidden = true; }
  };
  confirm.onclick = async () => {
    try {
      const text = area.value.trim().replace(/^```\w*\s*|\s*```$/g, '');
      const r = await api('/api/words/batch_import', JSON.parse(text));
      toast(`${t('done')}: +${r.new.length} / ${r.append.length}`);
      close();
      hooks.onImported();
    } catch (e) { fail(e); }
  };
}

async function exportView() {
  const opt = (v, label) => `<option value="${esc(v)}">${esc(label)}</option>`;
  try {
    const { sources } = await api('/api/overview');
    body.innerHTML = `<div class="row"><label>${t('scope')} <select id="scope">${
      ['favorites', 'stubborn', 'source', 'learned', 'all'].map((s) => opt(s, t('scope_' + s))).join('')}</select></label>
      <select id="src" hidden>${sources.map((s) => opt(s.tag, s.tag)).join('')}</select></div>
      <div class="row"><label>${t('format')} <select id="fmt">${opt('md', 'Markdown (A4)')}${opt('csv', 'CSV (Excel)')}${opt('json', 'JSON backup')}</select></label></div>
      <div class="row"><button id="save" class="primary">${t('save')}</button></div><p id="saved"></p>`;
    const scope = body.querySelector('#scope');
    scope.onchange = () => { body.querySelector('#src').hidden = scope.value !== 'source'; };
    body.querySelector('#save').onclick = async () => {
      try {
        const r = await api('/api/export/save', { scope: scope.value,
          format: body.querySelector('#fmt').value, source: body.querySelector('#src').value });
        body.querySelector('#saved').textContent = `${t('savedTo')}: ${r.path}`;
      } catch (e) { fail(e); }
    };
  } catch (e) { fail(e); }
}

function settingsView() {
  const s = state.settings;
  body.innerHTML = `<div class="row"><label>${t('hotkey')}<input id="hotkey" value="${esc(s.hotkey)}"></label></div>
    <div class="row"><label>${t('timerMode')} <select id="timerMode">
      <option value="pomodoro">${t('pomodoro')}</option><option value="elapsed">${t('elapsed')}</option></select></label>
      <button id="resetTimer">${t('resetTimer')}</button></div>
    <div class="row"><label style="flex:1">${t('token')}<input id="token" readonly value="${esc(apiToken)}"></label>
      <button id="copyToken">${t('copy')}</button></div>
    <div class="row"><button id="apply" class="primary">${t('apply')}</button></div>`;
  body.querySelector('#timerMode').value = s.timer_mode;
  body.querySelector('#copyToken').onclick = () => copyText(apiToken);
  body.querySelector('#resetTimer').onclick = () => hooks.resetTimer();
  body.querySelector('#apply').onclick = async () => {
    await hooks.save({ hotkey: body.querySelector('#hotkey').value.trim(),
      timer_mode: body.querySelector('#timerMode').value });
    close();
  };
}
