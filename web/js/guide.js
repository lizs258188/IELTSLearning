const k = (s) => `<kbd>${s}</kbd>`;
const table = (rows) => `<table>${rows.map(([a, b]) => `<tr><td>${a}</td><td>${b}</td></tr>`).join('')}</table>`;
const api = `<pre>GET  http://127.0.0.1:18432/api/words/known
     -> {"mastered": [...], "learning": [...]}

POST http://127.0.0.1:18432/api/words/batch_import
     Header: X-API-Token: &lt;copy from Settings&gt;
     Header: Content-Type: application/json
{"source_tag":"C18-T1-P2","words":[{"word":"mitigate",
 "en_definition":"If you mitigate something, you make it **less severe**.",
 "synonyms":[{"word":"alleviate","note":"ease"}],
 "zh_definition":"减轻","examples":["..."],
 "clues":{"root_hint":"","confusable":["militate"],"topic_cluster":""}}]}

GET  http://127.0.0.1:18432/api/export?scope=favorites&amp;format=md
     scope: favorites | stubborn | source (&amp;source=TAG) | learned | all
     format: md | csv | json</pre>
<pre># PowerShell example
$h = @{ "X-API-Token" = "PASTE_TOKEN" }
Invoke-RestMethod http://127.0.0.1:18432/api/words/batch_import -Method Post -Headers $h \`
  -ContentType "application/json; charset=utf-8" -InFile words.json</pre>`;

const keys = (d) => table([
  [k('Space') + ' / ' + k('Enter'), d[0]], [k('1') + k('2') + k('3'), d[1]], [k('R'), d[2]], [k('S'), d[3]],
  [k('L'), d[4]], [k('H'), d[5]], [k('C'), d[6]], [k('F'), d[7]], [k('Z'), d[8]],
  [k('Delete') + ' / ' + k('0'), d[9]], [k('Tab'), d[10]], [k('?'), d[11]], [k('Esc'), d[12]],
  [k('Ctrl+Alt+Space'), d[13]],
]);

const G = {
  en: {
    search: 'Search the guide…',
    tabs: [
      ['Quick start', `<p>Press ${k('Space')} to see the answer, then grade yourself with ${k('1')} ${k('2')} ${k('3')}.</p>${table([
        ['Balanced', 'One new word, then three due reviews. Up to 40 cards, at most 10 new.'],
        ['New Words First', 'Unlearned words, up to 40. After every 15, 2–3 of them come back.'],
        ['Review: Low Load', 'Learned words with at most 1 mistake and an interval of 3 days or more.'],
        ['Review: High Load', 'Words missed twice or more, or missed in the last 48 hours, then other due words. Spelling mode; each word needs two Good answers in a row.'],
        ['Favorites', 'Starred words only. Pick all, low or high load beside the mode list.'],
      ])}<p><b>Scheduling.</b> Again: back in this session, next review in 1 day. Hard: interval × 1.2. Good: 1, 3, 7 days, then × 2.5 (at most 365). Passing a card before it is due does not push it further out.</p>
      <p><b>Spelling.</b> Only the right letter is accepted. ${k('Ctrl+H')} reveals one letter. No mistakes suggests Good, mistakes or hints suggest Hard. Press ${k('Space')} twice to give up. Clues (L) open after the answer is shown. Use an English input method.</p>`],
      ['Shortcuts', `${keys(['Show answer; submit spelling; accept the suggested grade', 'Again / Hard / Good (after the answer is shown)', 'Replay UK audio', 'Recognition / Spelling', 'Semantic clues', 'Reveal next letter', 'Chinese definition', 'Favorite, then pick a #tag', 'Undo last grade', 'Mark as mastered', 'Next study mode', 'This guide', 'Close the open panel; otherwise hide to the tray', 'Quick lookup from any app (changeable in Settings)'])}<p>While typing a spelling, add ${k('Ctrl')} to letter shortcuts.</p>`],
      ['Offline audio', `<p>When you are online, the app downloads UK pronunciations from Youdao into <code>audio_uk</code> in the background. The top bar shows progress.</p><p>If a file is missing, the Windows offline voice is used (Microsoft Hazel if installed, otherwise another British or English voice). To add a British voice: Windows Settings → Time &amp; language → Speech → Add voices → English (United Kingdom).</p><p>Downloading sends each word to Youdao.</p>`],
      ['PDF → AI → JSON', `<ol><li>Open Import JSON and click <b>Copy AI Extraction Prompt</b>. It lists your mastered words so they are skipped.</li><li>Give the prompt and your PDF passage to an AI assistant.</li><li>Paste the reply, click <b>Preview</b>, check the table, then <b>Confirm import</b>.</li></ol><p>Existing words keep their progress. New example sentences are appended and empty fields are filled; nothing is overwritten. Mastered words are skipped.</p><p>Data lives beside the app: <code>ielts_vocab.db</code>, with daily copies of the last 7 days in <code>backups</code>. To restore, quit the app, delete <code>ielts_vocab.db-wal</code> and <code>-shm</code> if present, and copy a backup over the database.</p>`],
      ['External agents', `<p>The API listens only on this computer. Reading needs no token; writing needs the token from Settings. Requests from web pages are refused.</p>${api}`],
    ],
  },
  zh: {
    search: '搜索指南…',
    tabs: [
      ['快速上手', `<p>按 ${k('Space')} 查看答案，再用 ${k('1')} ${k('2')} ${k('3')} 自评。</p>${table([
        ['均衡模式', '1 个新词配 3 个到期复习。每轮最多 40 张，新词最多 10 个。'],
        ['新词优先', '只学新词，最多 40 个。每学 15 个，回顾其中 2–3 个。'],
        ['低认知负荷', '错误不超过 1 次且间隔不少于 3 天的已学词。'],
        ['高认知负荷', '错过两次及以上或 48 小时内错过的词，其次是其他到期词。自动进入拼写，每个词需连续两次「认识」。'],
        ['仅收藏', '只练收藏词，可在模式旁选择全部 / 低负荷 / 高负荷。'],
      ])}<p><b>间隔规则。</b>不认识：本轮内重现，1 天后复习。模糊：间隔 × 1.2。认识：1、3、7 天，之后 × 2.5（最长 365 天）。未到期就答对，不会再推迟。</p>
      <p><b>拼写。</b>只接受正确字母。${k('Ctrl+H')} 提示一个字母。无错误建议「认识」，有错误或提示建议「模糊」。连按两次 ${k('Space')} 放弃。线索 (L) 在显示答案后可用。请使用英文输入法。</p>`],
      ['快捷键', `${keys(['显示答案；提交拼写；接受建议评分', '不认识 / 模糊 / 认识（显示答案后）', '重播英音', '认读 / 拼写切换', '语义线索', '提示下一个字母', '中文释义', '收藏，并可选 #标签', '撤销上次评分', '标记为已掌握', '切换学习模式', '打开本指南', '关闭当前面板；否则隐藏到系统托盘', '在任意应用中快速查词（可在设置中修改）'])}<p>拼写输入时，字母快捷键需加 ${k('Ctrl')}。</p>`],
      ['离线音频', `<p>联网时，程序在后台从有道下载英式发音到 <code>audio_uk</code> 文件夹，顶栏显示进度。</p><p>缺少文件时使用 Windows 离线语音（优先 Microsoft Hazel，否则用其他英式或英语语音）。添加英式语音：Windows 设置 → 时间和语言 → 语音 → 添加语音 → 英语（英国）。</p><p>下载时，单词会发送给有道。</p>`],
      ['PDF → AI → JSON', `<ol><li>打开「导入 JSON」，点击<b>复制 AI 提取提示词</b>。提示词包含已掌握词，AI 会跳过。</li><li>把提示词和 PDF 文章交给 AI 助手。</li><li>粘贴返回结果，点<b>预览</b>核对，再<b>确认导入</b>。</li></ol><p>已有单词保留进度，只追加新例句、补全空字段，不覆盖内容。已掌握词会跳过。</p><p>数据在程序目录：<code>ielts_vocab.db</code>，<code>backups</code> 保留最近 7 天。恢复时先退出程序，删除 <code>ielts_vocab.db-wal</code> 和 <code>-shm</code>（如有），再用备份覆盖数据库。</p>`],
      ['外部 Agent', `<p>API 仅监听本机。读取无需令牌，写入需使用设置中的令牌；来自网页的请求会被拒绝。</p>${api}`],
    ],
  },
};

export function renderGuide(root, lang) {
  const g = G[lang] || G.en;
  root.innerHTML = `<input id="guideSearch" type="search" placeholder="${g.search}">
    <div class="tabs">${g.tabs.map(([name], i) => `<button data-tab="${i}" aria-selected="${!i}">${name}</button>`).join('')}</div>
    <div class="pages">${g.tabs.map(([name, html], i) => `<section data-page="${i}" ${i ? 'hidden' : ''}><h3>${name}</h3>${html}</section>`).join('')}</div>`;
  const tabs = [...root.querySelectorAll('[data-tab]')];
  const pages = [...root.querySelectorAll('[data-page]')];
  const select = (n) => tabs.forEach((b, i) => {
    b.setAttribute('aria-selected', i === n);
    pages[i].hidden = i !== n;
  });
  tabs.forEach((b, i) => { b.onclick = () => select(i); });
  root.querySelector('#guideSearch').oninput = (e) => {
    const q = e.target.value.trim().toLowerCase();
    if (!q) return select(0);
    pages.forEach((p, i) => {
      p.hidden = !p.textContent.toLowerCase().includes(q);
      tabs[i].setAttribute('aria-selected', !p.hidden);
    });
  };
}
