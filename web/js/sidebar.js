import { api, esc } from './api.js';
import { t } from './i18n.js';
import { state, fail } from './state.js';

export async function refresh() {
  if (!document.body.classList.contains('side-open')) return;
  try {
    const { heatmap, sources } = await api('/api/overview');
    const pad = (new Date(heatmap[0].date + 'T00:00').getDay() + 6) % 7; // weeks start Monday
    document.getElementById('heatmap').innerHTML = '<i style="visibility:hidden"></i>'.repeat(pad)
      + heatmap.map((d) => {
        const level = d.count ? Math.min(1, 0.3 + d.count / 50) : 0;
        const bg = level ? `background:rgba(var(--heat),${level})` : '';
        return `<i style="${bg}" title="${d.date}: ${d.count}"></i>`;
      }).join('');
    document.getElementById('sourceFilter').innerHTML = `<option value="">${t('allSources')}</option>`
      + sources.map((s) => `<option value="${esc(s.tag)}">${esc(s.tag)} (${s.count})</option>`).join('');
    document.getElementById('sourceFilter').value = state.source;
    for (const d of document.querySelectorAll('#sidebar details')) if (d.open) await fill(d);
  } catch (e) { fail(e); }
}

async function fill(details) {
  const { words } = await api(`/api/words/list?kind=${details.dataset.list}`);
  details.querySelector('.wordlist').innerHTML = words.map((w) =>
    `<button class="chip" data-word="${esc(w.word)}">${esc(w.word)}</button>`).join('')
    || `<span class="meta">${t('none')}</span>`;
}

export function setup(onPick) {
  for (const d of document.querySelectorAll('#sidebar details')) {
    d.addEventListener('toggle', () => d.open && fill(d).catch(fail));
    d.addEventListener('click', async (e) => {
      const { word } = e.target.dataset;
      if (word) onPick((await api(`/api/words/lookup?word=${encodeURIComponent(word)}`)).word);
    });
  }
}
