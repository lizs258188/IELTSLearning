const token = document.querySelector('meta[name="api-token"]').content;

export async function api(path, body) {
  const opts = body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Token': token, 'X-Client': 'gui' },
    body: JSON.stringify(body),
  };
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}
export const apiToken = token;

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// Matches a word and its common inflections (mitigate, mitigated, mitigating).
function formsRe(word) {
  const parts = word.split(' ').filter((p, i, a) => a.length === 1 || p.length > 2);
  const alts = (parts.length ? parts : [word]).map((p) => {
    const stem = p.length > 3 && /[ey]$/.test(p) ? p.slice(0, -1) : p;
    return escapeRe(stem) + '[a-z]{0,5}';
  });
  return new RegExp(`\\b(?:${alts.join('|')})\\b`, 'gi');
}

export function definitionHtml(w, gapped = false) {
  let html = esc(w.en_definition);
  if (gapped) return html.replace(/\*\*/g, '').replace(formsRe(esc(w.word)), '_____');
  if (html.includes('**')) return html.replace(/\*\*(.+?)\*\*/g, '<mark>$1</mark>');
  for (const s of w.synonyms || []) {
    html = html.replace(new RegExp(`\\b${escapeRe(esc(s.word))}\\b`, 'gi'), '<mark>$&</mark>');
  }
  return html;
}

export const exampleHtml = (word, text) =>
  esc(text).replace(formsRe(esc(word)), '<strong>$&</strong>');

const player = new Audio();
export function play(word) {
  const q = encodeURIComponent(word);
  const fallback = () => {
    player.onerror = null;
    player.src = `/api/tts/uk?word=${q}`;
    player.play().catch(() => {});
  };
  player.onerror = fallback; // not cached yet: use the offline voice
  player.src = `/api/audio/file/${q}`;
  player.play().catch(() => {});
}
