// 注目銘柄タブ:騰落率の時系列(直近20営業日の前日比%)。
// 行=日付(新しい順)、列=銘柄(bottom-up.json の timeseries_order の順)。見出しに20日平均売買代金。
// テーマ単位のまとめ列(bottom-up.json の timeseries_groups)は押すと開いて構成銘柄の列が出る。値は単純平均。
// 平日昼は data_groups/attention_live.json(GitHub Actions が11:35ごろ書く)から当日の前引け行を一番上に足す。
// 普段は data_groups/attention_ts.json(毎日 build_attention_ts.py が作る小さいファイル)を読む。
// それが data_groups の更新日より古い/無いときは data_groups/prices.json から同じ計算をする。
(function () {
  'use strict';
  const root = document.getElementById('ts');
  if (!root) return;
  const DAYS = 20;
  const WD = '日月火水木金土';
  const bust = '?v=' + Date.now();
  const get = (p) => fetch(p + bust, { cache: 'no-store' }).then((r) => { if (!r.ok) throw Error(p); return r.json(); });
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  function fromPrices(list, pr) {
    const items = list.items || [];
    const names = new Map(items.map((x) => [String(x.code || '').toUpperCase(), x.name || '']));
    const themes = new Map(items.map((x) => [String(x.code || '').toUpperCase(), x.theme || '']));
    const order = [...new Set([...(list.timeseries_order || []).map((c) => String(c).toUpperCase()), ...names.keys()])].filter((c) => names.has(c));
    const n = Math.min(DAYS, pr.dates.length - 1), L = pr.dates.length;
    const stocks = [], skipped = [];
    for (const code of order) {
      if (!/^\d[0-9A-Z]{3}$/.test(code)) { skipped.push({ code, name: names.get(code), why: '東証コードではない' }); continue; }
      const s = pr.stocks[code];
      if (!s) { skipped.push({ code, name: names.get(code), why: '株価データがまだ無い' }); continue; }
      const p = [];
      for (let i = L - n; i < L; i++) { const a = s.c[i - 1], b = s.c[i]; p.push(a && b ? Math.round((b / a - 1) * 10000) / 100 : null); }
      stocks.push({ code, name: names.get(code), close: s.c[L - 1], tv: s.tv, theme: themes.get(code), p });
    }
    return { updated: pr.dates[L - 1], dates: pr.dates.slice(L - n), stocks, skipped, groups: list.timeseries_groups || [] };
  }

  // 売買代金(百万円)を 億/万 で短く書く
  function yen(m) {
    if (m == null || isNaN(m)) return '—';
    const oku = m / 100;
    if (oku >= 100) return Math.round(oku).toLocaleString('ja-JP') + '億';
    if (oku >= 1) return oku.toFixed(1) + '億';
    return Math.round(m * 100).toLocaleString('ja-JP') + '万';
  }

  function tint(v) {
    if (v == null) return '';
    const a = Math.min(1, Math.abs(v) / 6) * 0.55 + 0.06;
    return v > 0 ? `rgba(255,92,92,${a.toFixed(2)})` : v < 0 ? `rgba(70,150,255,${a.toFixed(2)})` : '';
  }

  // まとめ列(テーマ単位)の開閉。端末ごとに覚える
  const OPEN_KEY = 'attention-ts-open';
  let open = new Set();
  try { open = new Set(JSON.parse(localStorage.getItem(OPEN_KEY) || '[]')); } catch (e) { /* 保存できない環境 */ }
  let last = null;

  const mean = (a) => { const v = a.filter((x) => x != null); return v.length ? Math.round(v.reduce((x, y) => x + y, 0) / v.length * 100) / 100 : null; };
  const fmt = (v) => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2);

  // 表に並べる列を作る。まとめ対象のテーマは最初の銘柄の位置に「まとめ列」を置き、開いていれば構成銘柄を続ける
  function columns(d) {
    const gmap = new Map((d.groups || []).map((g) => [g.theme, g.label || g.theme]));
    const gsort = new Map((d.groups || []).map((g) => [g.theme, g.sort || '']));
    const members = new Map();
    for (const s of d.stocks) if (gmap.has(s.theme)) { if (!members.has(s.theme)) members.set(s.theme, []); members.get(s.theme).push(s); }
    // sort:"tv" のまとめ列は、開いたときの構成銘柄を20日平均売買代金の多い順に並べる(毎日の数字で並び替わる)
    for (const [t, m] of members) if (gsort.get(t) === 'tv') m.sort((a, b) => (b.tv ?? -1) - (a.tv ?? -1));
    const cols = [], done = new Set();
    for (const s of d.stocks) {
      const m = members.get(s.theme);
      if (!m || m.length < 2) { cols.push({ kind: 'stock', s }); continue; }
      if (done.has(s.theme)) continue;
      done.add(s.theme);
      const isOpen = open.has(s.theme);
      cols.push({ kind: 'group', theme: s.theme, label: gmap.get(s.theme), m, isOpen });
      if (isOpen) for (const x of m) cols.push({ kind: 'stock', s: x, member: true });
    }
    return cols;
  }

  function cell(v) {
    const td = el('td', v > 0 ? 'up' : v < 0 ? 'dn' : '', fmt(v));
    td.style.background = tint(v);
    return td;
  }

  // 上場来高値の更新(data_ath/events.json と前引けの attention_live.json の ath)。
  // 更新した日のマスを金色の枠で囲む。半年以上ぶりの更新は、一番上の行(いちばん新しい日)のときだけ点滅させる
  let athEv = new Map();
  function setAth(j) {
    athEv = new Map();
    for (const [code, list] of Object.entries((j && j.ev) || {})) athEv.set(code, new Map(list.map((e) => [e[0], { prev: e[1], long: !!e[2] }])));
  }
  const athOf = (code, date, live) => live ? ((live.ath || {})[code] ? { prev: live.ath[code][0], long: !!live.ath[code][1] } : null)
    : (athEv.get(code) || new Map()).get(date) || null;
  function markAth(td, hits, top) {
    if (!hits.length) return;
    const long = hits.some((h) => h.e.long);
    td.classList.add('ath');
    if (long) td.classList.add('ath-long');
    if (long && top) td.classList.add('blink');
    td.title = hits.map((h) => `${h.name}：上場来高値を更新（前回の高値は ${h.e.prev}${h.e.long ? '・半年以上ぶり' : ''}）`).join('\n');
  }

  // 一番新しい日に上場来高値を更新した銘柄は、銘柄名も金色にする(半年以上ぶりなら点滅)
  function markName(th, hits) {
    if (!hits.length) return;
    th.classList.add('ath-name');
    if (hits.some((h) => h.e.long)) th.classList.add('blink');
    const b = el('span', 'athb', hits.some((h) => h.e.long) ? '上場来高値 半年超' : '上場来高値');
    th.append(b);
  }

  function render(d, live) {
    last = [d, live];
    const liveRow = live && live.date > d.dates[d.dates.length - 1];
    const topDate = liveRow ? live.date : d.dates[d.dates.length - 1];
    const topHits = (list) => list.map((s) => ({ name: s.name, e: athOf(s.code, topDate, liveRow ? live : null) })).filter((h) => h.e);
    root.querySelector('.ts-status').textContent =
      `${d.dates[0].slice(5).replace('-', '/')}〜${d.dates[d.dates.length - 1].slice(5).replace('-', '/')}・${d.stocks.length}銘柄`;
    const cols = columns(d);
    const table = el('table', 'ts-table');
    const thead = table.createTHead();
    const r1 = thead.insertRow(), head = thead.insertRow();
    r1.className = 'tvrow';
    const tv0 = el('th', 'ts-date tvl');
    tv0.append(el('span', '', '売買代金'), el('small', '', '20日平均'));
    r1.append(tv0);
    head.append(el('th', 'ts-date', '日付'));
    for (const c of cols) {
      if (c.kind === 'group') {
        const sum = c.m.reduce((x, s) => x + (s.tv || 0), 0);
        const t = el('th', 'tv grp', yen(sum));
        t.title = '構成銘柄の合計';
        r1.append(t);
        const th = el('th', 'ts-name grp' + (c.isOpen ? ' open' : ''));
        const btn = el('button', 'gbtn');
        btn.type = 'button';
        btn.setAttribute('aria-expanded', String(c.isOpen));
        btn.append(el('span', 'nm nw', c.label), el('span', 'cd', `${c.m.length}銘柄平均 ${c.isOpen ? '▾' : '▸'}`));
        btn.addEventListener('click', () => {
          if (open.has(c.theme)) open.delete(c.theme); else open.add(c.theme);
          try { localStorage.setItem(OPEN_KEY, JSON.stringify([...open])); } catch (e) { /* 保存できない環境 */ }
          render(...last);
        });
        th.append(btn);
        markName(th, topHits(c.m));
        head.append(th);
      } else {
        const s = c.s;
        r1.append(el('th', 'tv' + (c.member ? ' mem' : ''), yen(s.tv)));
        const th = el('th', 'ts-name' + (c.member ? ' mem' : ''));
        // 銘柄名を押すと株探のチャートタブを別タブで開く
        const a = el('a', 'stk');
        a.href = `https://kabutan.jp/stock/chart?code=${encodeURIComponent(s.code)}`;
        a.target = '_blank';
        a.rel = 'noopener';
        a.draggable = false;
        a.append(el('span', s.name.length <= 6 ? 'nm nw' : 'nm', s.name), el('span', 'cd', s.code));
        th.append(a);
        th.title = `${s.code} ${s.name}（株探のチャートを開く）`;
        markName(th, topHits([s]));
        head.append(th);
      }
    }
    const val = (c, get) => c.kind === 'group' ? mean(c.m.map(get)) : get(c.s);
    const hitsAt = (c, date, lv) => (c.kind === 'group' ? c.m : [c.s]).map((s) => ({ name: s.name, e: athOf(s.code, date, lv) })).filter((h) => h.e);
    const body = table.createTBody();
    if (live && live.date > d.dates[d.dates.length - 1]) {
      const tr = body.insertRow();
      tr.className = 'live';
      const dt = new Date(live.date + 'T00:00:00');
      const td0 = el('th', 'ts-date');
      td0.scope = 'row';
      td0.append(el('span', '', `${dt.getMonth() + 1}/${dt.getDate()}`), el('small', '', '前引け'));
      td0.title = '取得 ' + live.as_of;
      tr.append(td0);
      for (const c of cols) { const td = cell(val(c, (s) => live.p[s.code])); if (c.kind === 'group') td.classList.add('grp'); if (c.member) td.classList.add('mem'); markAth(td, hitsAt(c, live.date, live), true); tr.append(td); }
    }
    for (let i = d.dates.length - 1; i >= 0; i--) {
      const tr = body.insertRow();
      const dt = new Date(d.dates[i] + 'T00:00:00');
      const td0 = el('th', 'ts-date');
      td0.scope = 'row';
      td0.append(el('span', '', `${dt.getMonth() + 1}/${dt.getDate()}`), el('small', '', WD[dt.getDay()]));
      tr.append(td0);
      for (const c of cols) { const td = cell(val(c, (s) => s.p[i])); if (c.kind === 'group') td.classList.add('grp'); if (c.member) td.classList.add('mem'); markAth(td, hitsAt(c, d.dates[i], null), d.dates[i] === topDate); tr.append(td); }
    }
    const wrap = root.querySelector('.ts-wrap');
    const sl = wrap.scrollLeft, st = wrap.scrollTop;
    wrap.replaceChildren(table);
    wrap.scrollLeft = sl; wrap.scrollTop = st;
    const notes = root.querySelector('.ts-skipped');
    notes.textContent = d.skipped && d.skipped.length
      ? '表に出ない銘柄：' + d.skipped.map((x) => `${x.name}（${x.code}・${x.why}）`).join('、')
      : '';
  }

  // マウスで表を掴んでドラッグするとスクロールする(スマホ・タブレットは指で元々スクロールできるので触らない)
  (function dragScroll() {
    const wrap = root.querySelector('.ts-wrap');
    if (!wrap) return;
    let st = null, moved = false;
    wrap.addEventListener('pointerdown', (e) => {
      if (e.pointerType !== 'mouse' || e.button !== 0) return;
      st = { x: e.clientX, y: e.clientY, l: wrap.scrollLeft, t: wrap.scrollTop, id: e.pointerId };
      moved = false;
    });
    wrap.addEventListener('pointermove', (e) => {
      if (!st || e.pointerId !== st.id) return;
      const dx = e.clientX - st.x, dy = e.clientY - st.y;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
      if (!moved) { moved = true; wrap.classList.add('dragging'); try { wrap.setPointerCapture(st.id); } catch (err) { /* 古いブラウザ */ } }
      wrap.scrollLeft = st.l - dx;
      wrap.scrollTop = st.t - dy;
      e.preventDefault();
    });
    const end = (e) => {
      if (!st || e.pointerId !== st.id) return;
      st = null;
      wrap.classList.remove('dragging');
    };
    wrap.addEventListener('pointerup', end);
    wrap.addEventListener('pointercancel', end);
    // ドラッグ直後のクリック(まとめ列ボタンの開閉など)は無視する
    wrap.addEventListener('click', (e) => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
    wrap.addEventListener('dragstart', (e) => e.preventDefault());
  })();

  Promise.all([
    get('./data_personal/bottom-up.json'),
    get('./data_groups/index.json').catch(() => null),
    get('./data_groups/attention_ts.json').catch(() => null),
    get('./data_groups/attention_live.json').catch(() => null),
    get('./data_ath/events.json').catch(() => null),
  ]).then(([list, idx, ts, live, ath]) => {
    setAth(ath);
    const codes = new Set((list.items || []).map((x) => String(x.code || '').toUpperCase()));
    const fresh = ts && (!idx || ts.updated >= idx.updated) &&
      ts.stocks.every((s) => codes.has(s.code)) &&
      [...codes].every((c) => ts.stocks.some((s) => s.code === c) || (ts.skipped || []).some((s) => s.code === c));
    // まとめ列の設定は bottom-up.json を直接見る(attention_ts.json の作り直しを待たずに反映するため)
    if (fresh) return render({ ...ts, groups: list.timeseries_groups || ts.groups || [] }, live);
    root.querySelector('.ts-status').textContent = '株価ファイルから計算中…';
    return get('./data_groups/prices.json').then((pr) => render(fromPrices(list, pr), live));
  }).catch(() => {
    root.querySelector('.ts-status').textContent = '取得できませんでした。再読み込みしてください。';
  });
})();
