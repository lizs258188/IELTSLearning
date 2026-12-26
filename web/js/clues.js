import { api, esc, play, definitionHtml } from './api.js';
import { t } from './i18n.js';
import { state, current, fail } from './state.js';

const box = document.getElementById('clues');
let onStudy = () => {};
let onCluster = () => {};
export function setup(handlers) { ({ onStudy, onCluster } = handlers); }
export function closeClues() { box.hidden = true; box.innerHTML = ''; }

const link = (w) => `<button class="link" data-word="${esc(w)}">${esc(w)}</button>`;

export async function toggleClues() {
  const w = current();
  if (!box.hidden) return closeClues();
  if (!w || (state.spelling && !state.flipped)) return; // clues would give the spelling away
  const cluster = w.clues.topic_cluster || w.source_tag;
  let members = [];
  try {
    if (cluster) members = (await api(`/api/words/list?kind=cluster&tag=${encodeURIComponent(cluster)}`)).words;
  } catch (e) { fail(e); }
  if (current() !== w) return;
  const root = w.clues.root_hint || '';
  const [head, ...tail] = root.split('->');
  const rootHtml = tail.length
    ? `${esc(head)}→ ${tail.join('->').split(',').map((x) => link(x.trim())).join(', ')}`
    : esc(root);
  const none = `<span class="meta">${t('none')}</span>`;
  box.innerHTML = `<div class="clue-grid">
    <div><h4>${t('root')}</h4>${rootHtml || none}</div>
    <div><h4>${t('chain')}</h4>${w.synonyms.map((s) =>
    `<div>${link(s.word)} <span class="meta">${esc(s.note)}</span></div>`).join('') || none}</div>
    <div><h4>${t('confusable')}</h4>${(w.clues.confusable || []).map(link).join(' · ') || none}</div>
    <div><h4>${t('cluster')}${cluster ? ': ' + esc(cluster) : ''}</h4>
      <div class="chips">${members.map((m) => link(m.word)).join('') || none}</div>
      ${members.length ? `<div class="row"><button data-cluster="${esc(cluster)}">${t('reviewCluster')}</button></div>` : ''}</div>
    </div><div id="inspect"></div>`;
  box.hidden = false;
}

box.addEventListener('click', async (e) => {
  const { word, cluster, add } = e.target.dataset;
  try {
    if (cluster) return onCluster(cluster);
    if (add) {
      await api('/api/queue', { word: add });
      return inspect(add);
    }
    if (word) return inspect(word);
  } catch (err) { fail(err); }
});

async function inspect(word) {
  const { word: found } = await api(`/api/words/lookup?word=${encodeURIComponent(word)}`);
  const el = document.getElementById('inspect');
  if (!el) return;
  play(word);
  if (!found) {
    el.innerHTML = `<p><b>${esc(word)}</b> ${t('notInLib')} <button data-add="${esc(word)}">${t('add')}</button></p>`;
    return;
  }
  el.innerHTML = `<h3>${esc(found.word)} <span class="meta">${esc(found.phonetic)}</span></h3>
    <p class="definition">${definitionHtml(found)}</p>
    ${found.en_definition && found.status !== 'mastered' ? `<button id="studyNow">${t('studyNow')}</button>` : ''}`;
  el.querySelector('#studyNow')?.addEventListener('click', () => onStudy(found));
}
