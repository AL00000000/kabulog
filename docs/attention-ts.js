// 注目銘柄タブ:騰落率の時系列(直近20営業日の前日比%)。
// 行=日付(新しい順)、列=銘柄(bottom-up.json の timeseries_order の順)。見出しに20日平均売買代金。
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
    const order = [...new Set([...(list.timeseries_order || []).map((c) => String(c).toUpperCase()), ...names.keys()])].filter((c) => names.has(c));
    const n = Math.min(DAYS, pr.dates.length - 1), L = pr.dates.length;
    const stocks = [], skipped = [];
    for (const code of order) {
      if (!/^\d[0-9A-Z]{3}$/.test(code)) { skipped.push({ code, name: names.get(code), why: '東証コードではない' }); continue; }
      const s = pr.stocks[code];
      if (!s) { skipped.push({ code, name: names.get(code), why: '株価データがまだ無い' }); continue; }
      const p = [];
      for (let i = L - n; i < L; i++) { const a = s.c[i - 1], b = s.c[i]; p.push(a && b ? Math.round((b / a - 1) * 10000) / 100 : null); }
      stocks.push({ code, name: names.get(code), close: s.c[L - 1], tv: s.tv, p });
    }
    return { updated: pr.dates[L - 1], dates: pr.dates.slice(L - n), stocks, skipped };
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

  function render(d, live) {
    root.querySelector('.ts-status').textContent =
      `${d.dates[0].slice(5).replace('-', '/')}〜${d.dates[d.dates.length - 1].slice(5).replace('-', '/')}・${d.stocks.length}銘柄`;
    const table = el('table', 'ts-table');
    const thead = table.createTHead();
    const r1 = thead.insertRow(), head = thead.insertRow();
    r1.className = 'tvrow';
    const tv0 = el('th', 'ts-date tvl');
    tv0.append(el('span', '', '売買代金'), el('small', '', '20日平均'));
    r1.append(tv0);
    head.append(el('th', 'ts-date', '日付'));
    for (const s of d.stocks) {
      r1.append(el('th', 'tv', yen(s.tv)));
      const th = el('th', 'ts-name');
      th.append(el('span', s.name.length <= 6 ? 'nm nw' : 'nm', s.name), el('span', 'cd', s.code));
      th.title = `${s.code} ${s.name}`;
      head.append(th);
    }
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
      for (const s of d.stocks) {
        const v = live.p[s.code];
        const td = el('td', v > 0 ? 'up' : v < 0 ? 'dn' : '', v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2));
        td.style.background = tint(v);
        tr.append(td);
      }
    }
    for (let i = d.dates.length - 1; i >= 0; i--) {
      const tr = body.insertRow();
      const dt = new Date(d.dates[i] + 'T00:00:00');
      const td0 = el('th', 'ts-date');
      td0.scope = 'row';
      td0.append(el('span', '', `${dt.getMonth() + 1}/${dt.getDate()}`), el('small', '', WD[dt.getDay()]));
      tr.append(td0);
      for (const s of d.stocks) {
        const v = s.p[i];
        const td = el('td', v > 0 ? 'up' : v < 0 ? 'dn' : '', v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2));
        td.style.background = tint(v);
        tr.append(td);
      }
    }
    const wrap = root.querySelector('.ts-wrap');
    wrap.replaceChildren(table);
    const notes = root.querySelector('.ts-skipped');
    notes.textContent = d.skipped && d.skipped.length
      ? '表に出ない銘柄：' + d.skipped.map((x) => `${x.name}（${x.code}・${x.why}）`).join('、')
      : '';
  }

  Promise.all([
    get('./data_personal/bottom-up.json'),
    get('./data_groups/index.json').catch(() => null),
    get('./data_groups/attention_ts.json').catch(() => null),
    get('./data_groups/attention_live.json').catch(() => null),
  ]).then(([list, idx, ts, live]) => {
    const codes = new Set((list.items || []).map((x) => String(x.code || '').toUpperCase()));
    const fresh = ts && (!idx || ts.updated >= idx.updated) &&
      ts.stocks.every((s) => codes.has(s.code)) &&
      [...codes].every((c) => ts.stocks.some((s) => s.code === c) || (ts.skipped || []).some((s) => s.code === c));
    if (fresh) return render(ts, live);
    root.querySelector('.ts-status').textContent = '株価ファイルから計算中…';
    return get('./data_groups/prices.json').then((pr) => render(fromPrices(list, pr), live));
  }).catch(() => {
    root.querySelector('.ts-status').textContent = '取得できませんでした。再読み込みしてください。';
  });
})();
