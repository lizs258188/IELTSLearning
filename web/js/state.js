import { t } from './i18n.js';

export const state = {
  settings: { theme: 'dark', lang: 'en', mode: 'balanced', fav_load: 'all', timer_mode: 'pomodoro' },
  source: '', cluster: '', queue: [], done: 0, total: 0, history: [], busy: false,
  flipped: false, spelling: null, showZh: false,
};
export const current = () => state.queue[0];

export function toast(message) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = message;
  document.getElementById('toasts').append(el);
  setTimeout(() => el.remove(), 4500);
}
export const fail = (e) => toast(e.message || String(e));

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const box = document.createElement('textarea');
    box.value = text;
    document.body.append(box);
    box.select();
    document.execCommand('copy');
    box.remove();
  }
  toast(t('copied'));
}
