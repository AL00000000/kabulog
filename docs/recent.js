/* 株ログ：タブを更新の新しい順に並べて見る。本人の依頼 2026-12-23
   「新しく更新されたものから順に見る機能がほしい」
   - 上の「更新順」ボタンで、タブの一覧を分類別ではなく、更新日の新しい順の1列にする
   - 更新日は、データの最終更新日（ボタンにカーソルを当てたときの「最終更新: …」）と、
     仮説検証などの「…掲載」「…追記」の日付のうち、一番新しいもの。説明文の日付も見る
   - それで日付が出ないタブは、表示しているページ（docs/ の .html）をGitHubで最後に変更した日を使う
     （GitHubのAPIに聞く。1日に1回までにして、結果はブラウザに覚えておく）
   - それでも分からないタブは一番下にまとめる
   - 上の絞り込みで「仮説検証等」「毎日更新」などの分類だけにできる。選んだ分類は覚えておく
   追加 2026-12-23（本人の依頼「更新順とは別に、タブそのものの作成順も作って、新しいものから上になっていくように」）
   - 「作成順」に切り替えると、タブが株ログに初めて入った日時の新しい順に並ぶ
   - 作成日時は data_tabcreated/created.json（tab_created.py がGitの履歴から作る。タブを足したら tab_created.py を実行）
   - そこに無いタブは「掲載」の日付を使い、それも無ければ一番上に「新しく追加」として出す */
(function () {
  'use strict';
  const $ = (i) => document.getElementById(i);
  const nav = $('tabNav'), btn = $('recentBtn');
  if (!nav || !btn) return;
  const KEY = 'kabulogRecentGroup', MKEY = 'kabulogRecentMode';
  let mode = 'upd';                              // upd=更新順 / new=作成順
  try { mode = localStorage.getItem(MKEY) === 'new' ? 'new' : 'upd'; } catch (e) { /* 既定は更新順 */ }
  let CREATED = null;
  fetch('./data_tabcreated/created.json?t=' + Date.now()).then((r) => r.ok ? r.json() : {}).then((j) => { CREATED = j; if (nav.classList.contains('recent')) draw(); }).catch(() => { CREATED = {}; });
  // タブの「掲載」日付（作成日時の代わり）
  const postedIn = (text) => { let best = ''; for (const m of String(text || '').matchAll(/(20\d\d)-(\d\d)-(\d\d)掲載/g)) { const d = `${m[1]}-${m[2]}-${m[3]}`; if (!best || d < best) best = d; } return best; };
  const label = (t) => [...t.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join('').trim();
  const ymdJST = (d) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tokyo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
  const daysAgo = (ymd) => Math.round((Date.parse(ymdJST(new Date())) - Date.parse(ymd)) / 86400000);
  // 文中の日付（2026-12-23 / 2026/12/23）のうち一番新しいものを返す。未来の日付は除く
  function latestIn(text) {
    const today = ymdJST(new Date());
    let best = '';
    for (const m of String(text || '').matchAll(/(20\d\d)[-/](\d{1,2})[-/](\d{1,2})/g)) {
      const d = `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
      if (d <= today && d > best) best = d;
    }
    return best;
  }
  function whereOf(t) {
    const home = document.querySelector(`.tab-home[data-home="${t.dataset.tab}"]`) || t;   // NEW段へ移ったタブは元の場所で数える
    const grp = home.closest('.tabgroup'), cat = home.closest('.tabgroup-cat');
    const g = grp && grp.querySelector('.tabgroup-label') ? grp.querySelector('.tabgroup-label').textContent.trim() : '';
    const c = cat && cat.querySelector('.tabgroup-cat-label') ? cat.querySelector('.tabgroup-cat-label').textContent.trim() : '';
    return { g, c };
  }
  function collect() {
    return [...nav.querySelectorAll('.tab[data-tab]')].map((t) => {
      const id = t.dataset.tab, view = $(VIEW_ID[id]);
      // 説明文は「…掲載」「…追記」「…更新」の前後の日付だけを見る（期間の日付を拾わないため）
      const note = view ? [...view.querySelectorAll('.embed-note')].map((n) => (n.textContent.match(/[\d/-]{8,10}(掲載|追記|更新)[^）)]*/g) || []).join(' ')).join(' ') : '';
      let ymd = latestIn((t.title || '') + ' ' + note), git = false;
      const f = view && view.querySelector('iframe[data-src^="./"], iframe[src^="./"]');
      const file = f ? (f.dataset.src || f.getAttribute('src')).replace(/^\.\//, '').split(/[?#]/)[0] : '';
      if (!ymd && file && GIT[file] && GIT[file].d) { ymd = GIT[file].d; git = true; }
      const made = (CREATED && CREATED[id]) || '', posted = postedIn((t.title || '') + ' ' + (view ? [...view.querySelectorAll('.embed-note')].map((n) => n.textContent).join(' ') : ''));
      return { id, name: label(t), ymd, git, file, made: made || (posted ? posted + 'T00:00' : ''), ...whereOf(t) };
    });
  }

  // ---- 日付の無いタブは、ページの最終変更日をGitHubに聞く ----
  const GKEY = 'kabulogRecentGit', DAY = 86400000;
  let GIT = {};
  try { GIT = JSON.parse(localStorage.getItem(GKEY)) || {}; } catch (e) { GIT = {}; }
  let asking = false;
  async function askGit(rows) {
    if (asking) return;
    const need = rows.filter((x) => !x.ymd && x.file && !(GIT[x.file] && Date.now() - GIT[x.file].at < DAY));
    if (!need.length) return;
    asking = true;
    await Promise.all(need.map(async (x) => {
      try {
        const r = await fetch(`https://api.github.com/repos/AL00000000/kabulog/commits?path=docs/${encodeURIComponent(x.file)}&per_page=1`);
        if (!r.ok) return;                       // 回数制限などで聞けないときは、日付なしのまま
        const j = await r.json(), c = j[0] && j[0].commit;
        GIT[x.file] = { d: c ? ymdJST(new Date(c.committer.date)) : '', at: Date.now() };
      } catch (e) { /* 聞けなくても一覧は出す */ }
    }));
    try { localStorage.setItem(GKEY, JSON.stringify(GIT)); } catch (e) { /* 覚えられなくても動く */ }
    asking = false;
    if (nav.classList.contains('recent')) draw();
  }

  // ---- 画面 ----
  const box = document.createElement('div');
  box.className = 'navRecent';
  box.innerHTML = '<div class="nrHead"><div class="nrMode" role="group" aria-label="並べ方"><button type="button" class="barBtn" data-mode="upd">更新順</button><button type="button" class="barBtn" data-mode="new">作成順</button></div><button type="button" class="barBtn" id="recentClose">分類別に戻す</button></div>' +
    '<div class="nrChips" id="recentChips" role="group" aria-label="分類で絞り込む"></div><div id="recentList"></div>';
  nav.prepend(box);
  const chips = $('recentChips'), list = $('recentList');
  let group = '';
  try { group = localStorage.getItem(KEY) || ''; } catch (e) { /* 既定はすべて */ }

  box.querySelectorAll('.nrMode button').forEach((b) => { b.onclick = () => { mode = b.dataset.mode; try { localStorage.setItem(MKEY, mode); } catch (e) { /* 覚えられなくても動く */ } draw(); }; });
  const fmt = (ymd) => { const ago = daysAgo(ymd); return ymd.slice(0, 4) !== ymdJST(new Date()).slice(0, 4) ? ymd.replaceAll('-', '/') : ymd.slice(5).replace('-', '/') + (ago === 0 ? ' 本日' : ago === 1 ? ' 昨日' : ago < 31 ? ` ${ago}日前` : ''); };
  function draw() {
    box.querySelectorAll('.nrMode button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
    if (mode === 'new') return drawNew();
    const all = collect();
    drawChips(all);
    const rows = all.filter((x) => !group || x.g === group)
      .sort((a, b) => (b.ymd || '').localeCompare(a.ymd || '') || a.name.localeCompare(b.name, 'ja'));
    const out = [];
    let undated = false;
    for (const x of rows) {
      if (!x.ymd && !undated) { undated = true; const h = document.createElement('p'); h.className = 'nrSep'; h.textContent = '日付の分からないタブ'; out.push(h); }
      const b = document.createElement('button'), d = document.createElement('span'), n = document.createElement('span'), w = document.createElement('small');
      b.type = 'button';
      if (document.querySelector(`.tab.active[data-tab="${x.id}"]`)) b.classList.add('on');
      d.className = 'nrDate';
      if (x.git) d.title = 'ページの最終変更日（GitHub）';
      if (x.ymd) { const ago = daysAgo(x.ymd); d.textContent = x.ymd.slice(5).replace('-', '/') + (ago === 0 ? ' 本日' : ago === 1 ? ' 昨日' : ago < 31 ? ` ${ago}日前` : ''); if (x.ymd.slice(0, 4) !== ymdJST(new Date()).slice(0, 4)) d.textContent = x.ymd.replaceAll('-', '/'); } else d.textContent = '—';
      n.className = 'nrName'; n.textContent = x.name;
      w.textContent = x.c && x.g !== x.c ? `${x.g}・${x.c}` : x.g;
      b.append(d, n, w);
      b.onclick = () => { switchTab(x.id); navOpen(false); };
      out.push(b);
    }
    list.replaceChildren(...out);
    askGit(all);
  }
  function drawChips(all) {
    const groups = [...new Set(all.map((x) => x.g).filter((g) => g && g !== 'NEW'))];
    if (group && !groups.includes(group)) group = '';
    chips.replaceChildren(...['', ...groups].map((g) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'barBtn'; b.textContent = g || 'すべて';
      b.setAttribute('aria-pressed', String(g === group));
      b.onclick = () => { group = g; try { localStorage.setItem(KEY, g); } catch (e) { /* 覚えられなくても動く */ } draw(); };
      return b;
    }));
  }
  // 作成順：作成日時の新しい順。作成日時の分からないタブ（＝created.json を作った後に足したタブ）は一番上
  function drawNew() {
    if (CREATED === null) { list.replaceChildren(Object.assign(document.createElement('p'), { className: 'nrSep', textContent: '作成日を読み込み中…' })); return; }
    const all = collect();
    drawChips(all);
    const rows = all.filter((x) => !group || x.g === group)
      .sort((a, b) => (!a.made) - (!b.made) || (b.made || '').localeCompare(a.made || '') || a.name.localeCompare(b.name, 'ja'));
    const out = [];
    let sepNew = false, sepOld = false;
    for (const x of rows) {
      if (!x.made && !sepNew) { sepNew = true; const h = document.createElement('p'); h.className = 'nrSep'; h.textContent = '新しく追加（作成日がまだ記録されていないタブ）'; out.push(h); }
      if (x.made && sepNew && !sepOld) { sepOld = true; const h = document.createElement('p'); h.className = 'nrSep'; h.textContent = '作成日の新しい順'; out.push(h); }
      const b = document.createElement('button'), d = document.createElement('span'), n = document.createElement('span'), w = document.createElement('small');
      b.type = 'button';
      if (document.querySelector(`.tab.active[data-tab="${x.id}"]`)) b.classList.add('on');
      d.className = 'nrDate';
      d.textContent = x.made ? fmt(x.made.slice(0, 10)) : '—';
      if (x.made) d.title = '作成: ' + x.made.replace('T', ' ');
      n.className = 'nrName'; n.textContent = x.name;
      w.textContent = x.c && x.g !== x.c ? `${x.g}・${x.c}` : x.g;
      b.append(d, n, w);
      b.onclick = () => { switchTab(x.id); navOpen(false); };
      out.push(b);
    }
    list.replaceChildren(...out);
  }
  function setMode(on) {
    nav.classList.toggle('recent', on);
    btn.setAttribute('aria-pressed', String(on));
    if (on) draw();
  }
  btn.onclick = () => {
    const on = !(nav.classList.contains('recent') && !nav.hidden);
    setMode(on);
    navOpen(on);
  };
  $('recentClose').onclick = () => setMode(false);
  // 一覧を閉じたら分類別に戻す（次に「タブ一覧」で開いたときはいつもの表示）
  new MutationObserver(() => { if (nav.hidden) setMode(false); }).observe(nav, { attributes: true, attributeFilter: ['hidden'] });
})();
/* 検索を開いたら更新順はやめる（同時に出すと両方隠れるため） */
(function () { const s = document.getElementById('searchBtn'), n = document.getElementById('tabNav'), r = document.getElementById('recentBtn');
  if (s && n && r) s.addEventListener('click', () => { n.classList.remove('recent'); r.setAttribute('aria-pressed', 'false'); }, true); })();
