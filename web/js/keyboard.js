export function install(actions) {
  document.addEventListener('keydown', (e) => {
    if (e.isComposing) return;
    const el = e.target;
    const spell = el.id === 'spellInput';
    const typing = !spell && el.matches('input:not([readonly]), textarea');

    if (e.key === 'Escape') { e.preventDefault(); return actions.escape(); }
    if (typing) return;
    if (actions.modalOpen()) {
      if (e.key === '?') { e.preventDefault(); actions.guide(); }
      return;
    }
    if (e.altKey || e.metaKey) return;

    const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    const letters = { r: 'replay', s: 'spell', l: 'clues', h: 'hint', c: 'zh', f: 'star', z: 'undo' };
    // In the spelling box letters are text, so their shortcuts need Ctrl.
    if (letters[key] && (spell ? e.ctrlKey : !e.ctrlKey)) {
      e.preventDefault();
      if (!e.repeat) actions[letters[key]]();
      return;
    }
    if (e.ctrlKey) return;
    let name = null;
    if (key === ' ' || key === 'Enter') {
      if (key === 'Enter' && el.matches('button, summary')) return; // activate the focused control
      name = 'submit';
    } else if (key === '1' || key === '2' || key === '3') name = 'g' + key;
    else if (key === '0' || key === 'Delete') name = 'master';
    else if (key === 'Tab') name = 'cycle';
    else if (key === '?') name = 'guide';
    if (!name) return;
    e.preventDefault();
    if (!e.repeat) actions[name]();
  });
}
