// 注目銘柄タブ:騰落率の時系列(直近20営業日の前日比%)。
// 行=日付(新しい順)、列=銘柄(bottom-up.json の timeseries_order の順)。見出しに20日平均売買代金。
// テーマ単位のまとめ列(bottom-up.json の timeseries_groups)は押すと開いて構成銘柄の列が出る。値は単純平均。
// 平日昼は data_groups/attention_live.json(GitHub Actions が11:35ごろ書く)から当日の前引け行を一番上に足す。
// 寄り付き後〜前引けまでは同じファイルに始値の前日比(stage="open")が入り、仮の値として「始値」の行で出す(本人の依頼 2026-12-15)。
// 朝は data_groups/us_morning.json(GitHub Actions が米国の引け後6:15以降に書く)から、米国株の前夜の値動きを次の東証の日の行として一番上に足す。
// 「今の値に更新」ボタン(本人の依頼 2026-12-28)を押すと attention_refresh.json を書き、PCのタスク attention-now(attention_now_poll.py・1分おき)が
// Yahoo!ファイナンス日本版から現在値を取って data_groups/attention_now.json(stage="now")に書く。live と now は取得時刻が新しい方を使う。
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

  // 米国株(東証コードでない銘柄)を東証の日付に当てはめる。build_attention_ts.py の us_col と同じ計算
  function usCol(u, dates, n, fx) {
    const ud = u.d, uc = u.c, uv = u.v, same = !!u.same_day;   // アジアの市場は東証と同じ日付の終値
    fx = u.fx || fx;
    const idx = (day) => { let k = -1; ud.forEach((x, j) => { if (x < day || (same && x === day)) k = j; }); return k; };
    const p = [];
    for (let i = dates.length - n; i < dates.length; i++) {
      const a = idx(dates[i - 1]), b = idx(dates[i]);
      p.push(a >= 0 && b > a && uc[a] ? Math.round((uc[b] / uc[a] - 1) * 10000) / 100 : null);
    }
    let tv = null;
    if (fx && ud.length) { const k = ud.length, m = Math.min(20, k); let t = 0; for (let j = k - m; j < k; j++) t += uc[j] * uv[j]; tv = Math.round(t / m * fx / 1e5) / 10; }
    return { close: uc.length ? uc[uc.length - 1] : null, tv, p, us: true, us_date: ud[ud.length - 1] || null, cur: u.cur || 'USD', sym: u.sym || '' };
  }

  function fromPrices(list, pr, us) {
    const items = list.items || [];
    const names = new Map(items.map((x) => [String(x.code || '').toUpperCase(), x.name || '']));
    const themes = new Map(items.map((x) => [String(x.code || '').toUpperCase(), x.theme || '']));
    const shorts = new Map(items.map((x) => [String(x.code || '').toUpperCase(), x.short || '']));
    const order = [...new Set([...(list.timeseries_order || []).map((c) => String(c).toUpperCase()), ...names.keys()])].filter((c) => names.has(c));
    const n = Math.min(DAYS, pr.dates.length - 1), L = pr.dates.length;
    const stocks = [], skipped = [];
    for (const code of order) {
      if (!/^\d[0-9A-Z]{3}$/.test(code)) {
        const u = ((us && us.stocks) || {})[code];
        if (!u || !u.d || !u.d.length) { skipped.push({ code, name: names.get(code), why: '海外株の株価データがまだ無い' }); continue; }
        stocks.push({ code, name: names.get(code), short: shorts.get(code) || undefined, theme: themes.get(code), ...usCol(u, pr.dates, n, us.fx) });
        continue;
      }
      const s = pr.stocks[code];
      if (!s) { skipped.push({ code, name: names.get(code), why: '株価データがまだ無い' }); continue; }
      const p = [];
      for (let i = L - n; i < L; i++) { const a = s.c[i - 1], b = s.c[i]; p.push(a && b ? Math.round((b / a - 1) * 10000) / 100 : null); }
      stocks.push({ code, name: names.get(code), short: shorts.get(code) || undefined, close: s.c[L - 1], tv: s.tv, theme: themes.get(code), p });
    }
    return { updated: pr.dates[L - 1], dates: pr.dates.slice(L - n), stocks, skipped, groups: list.timeseries_groups || [] };
  }

  // 朝の米国株(本人の依頼 2026-12-15「朝のできるだけ早い時間に」)。
  // 表の最新日(東証)より後に米国の取引日があれば、その値動きを「次の東証の日」の行にする。当てはめ方は usCol と同じ。
  // 前引けの行(attention_live)が同じ日にあれば、そこへ米国株の値を足す。
  const tokyoToday = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Tokyo' }).format(new Date());
  const isWeekend = (day) => { const w = new Date(day + 'T00:00:00Z').getUTCDay(); return w === 0 || w === 6; };
  function nextWeekday(day) {
    const t = new Date(day + 'T00:00:00Z');
    do t.setUTCDate(t.getUTCDate() + 1); while (t.getUTCDay() === 0 || t.getUTCDay() === 6);
    return t.toISOString().slice(0, 10);
  }
  function applyMorning(d, live, mo) {
    if (!mo || !mo.stocks || !d.dates.length) return live;
    const lastJp = d.dates[d.dates.length - 1], today = tokyoToday();
    const rowDate = today > lastJp && !isWeekend(today) ? today : nextWeekday(today > lastJp ? today : lastJp);
    const p = {};
    let any = false;
    for (const s of d.stocks) {
      if (!s.us) continue;
      const u = mo.stocks[s.code];
      if (!u || !u.d || !u.d.length) continue;
      const same = !!u.same_day;
      const idx = (day) => { let k = -1; u.d.forEach((x, j) => { if (x < day || (same && x === day)) k = j; }); return k; };
      // 株価の行も新しいほうの終値にする
      const ld = u.d[u.d.length - 1];
      if (!s.us_date || ld > s.us_date) { s.close = u.c[u.c.length - 1]; s.us_date = ld; }
      const a = idx(lastJp), b = idx(rowDate);
      if (a >= 0 && b > a && u.c[a]) { p[s.code] = Math.round((u.c[b] / u.c[a] - 1) * 10000) / 100; any = true; }
    }
    if (!any) return live;
    const asOf = String(mo.updated || '').replace('T', ' ').slice(0, 16);
    if (live && live.date === rowDate) return { ...live, p: { ...p, ...live.p }, us_as_of: asOf };
    if (live && live.date > lastJp) return live;
    return { date: rowDate, as_of: asOf, p, ath: {}, morning: true };
  }

  // 売買代金(百万円)を 億/万 で短く書く
  function yen(m) {
    if (m == null || isNaN(m)) return '—';
    const oku = m / 100;
    if (oku >= 100) return Math.round(oku).toLocaleString('ja-JP') + '億';
    if (oku >= 1) return oku.toFixed(1) + '億';
    return Math.round(m * 100).toLocaleString('ja-JP') + '万';
  }

  // 株価。前引けの行が出ているときは前日終値×(1+前引けの前日比)の概算
  function price(s, live) {
    let v = s.close;
    if (s.us && s.cur && s.cur !== 'USD') return v == null ? '—' : (s.cur === 'KRW' ? '₩' : s.cur + ' ') + v.toLocaleString('en-US', { maximumFractionDigits: v >= 1000 ? 0 : 2 });
    if (s.us) return v == null ? '—' : '$' + v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    if (live && v && live.p[s.code] != null) v = v * (1 + live.p[s.code] / 100);
    if (v == null || isNaN(v)) return '—';
    const dec = live || !Number.isInteger(v) ? (v < 1000 ? 1 : 0) : 0;
    return v.toLocaleString('ja-JP', { minimumFractionDigits: dec, maximumFractionDigits: dec });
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
  // open:true のまとめ列は開いた状態が既定(本人の指示 2026-12-16)。閉じたときだけ、その端末で覚える
  const CLOSED_KEY = 'attention-ts-closed';
  let closed = new Set();
  try { closed = new Set(JSON.parse(localStorage.getItem(CLOSED_KEY) || '[]')); } catch (e) { /* 保存できない環境 */ }
  const openByDefault = (t, groups) => (groups || []).some((g) => g.theme === t && g.open);
  const isOpenGroup = (t, groups) => openByDefault(t, groups) ? !closed.has(t) : open.has(t);
  let last = null;

  // ---- 列の並べ替え ----
  // 並びの正本は bottom-up.json の timeseries_order。ブラウザで並べ替えると、
  // GitHubトークン(銘柄メモと共通の kabulog_gh_token)があれば bottom-up.json に直接コミットし、
  // 無ければこの端末にだけ覚える。まとめ列は構成銘柄ごと1列として動かす。
  const ORDER_KEY = 'attention-ts-order';
  const REPO = 'AL00000000/kabulog', LIST_PATH = 'docs/data_personal/bottom-up.json';
  const ls = { get: (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* 保存できない環境 */ } },
    del: (k) => { try { localStorage.removeItem(k); } catch (e) { /* 保存できない環境 */ } } };
  const token = () => ls.get('kabulog_gh_token') || '';
  let listOrder = [];          // bottom-up.json の timeseries_order
  let editing = false, editMsg = '';
  // 銘柄メモの ●(stockmemo.js)。期間騰落率タブと同じく、メモありは赤・なしは青。
  // 名前の行は thead にあり stockmemo.js の自動検出の対象外なので、ここで直接付ける。
  // 押したときのモーダル表示とメモ読み込み後の色の更新は stockmemo.js 側が受け持つ。
  const memoApi = () => { try { return window.StockMemo || (window.parent !== window ? window.parent.StockMemo : null) || null; } catch (e) { return null; } };
  function memoDot(code, name) {
    const sm = memoApi();
    if (!sm) return null;
    const b = document.createElement('button');
    const h = !!(sm.hasMemo && sm.hasMemo(code));
    b.type = 'button';
    b.className = 'smemo-dot' + (h ? ' has' : '');
    b.dataset.smemo = code;
    b.dataset.smemoName = name || '';
    b.title = (h ? 'メモあり' : 'メモを書く') + '(' + code + ')';
    return b;
  }
  // まとめ列の所属。bottom-up.json の timeseries_groups に codes があればそれで決める(テーマ名と別に束ねたいとき。例:「小型」)、
  // 無ければ銘柄の theme がまとめ列の theme と同じものを束ねる
  const groupOf = (s, groups) => {
    const gs = groups || [];
    // 米国株は全部「米国株」の枠(us:true のまとめ列)にまとめる(本人の指示 2026-12-07)
    // 米国以外の海外株(韓国など)は codes で指定したまとめ列へ
    const usg = s.us && !gs.some((g) => Array.isArray(g.codes) && g.codes.map((c) => String(c).toUpperCase()).includes(s.code)) && gs.find((g) => g.us);   // 2026-12-27 香港のMiniMaxを足したので見出しを「海外株」にし、米国以外もこの枠へ(codesで別の列を指定した銘柄はそちら)
    if (usg) return usg.theme;
    const byCode = gs.find((g) => Array.isArray(g.codes) && g.codes.map((c) => String(c).toUpperCase()).includes(s.code));
    if (byCode) return byCode.theme;
    return s.theme && gs.some((g) => !Array.isArray(g.codes) && g.theme === s.theme) ? s.theme : null;
  };
  const keyOf = (s, groups) => { const g = groupOf(s, groups); return g ? 'g:' + g : s.code; };

  // 列のキー(銘柄コード or g:テーマ)の並び。端末の並び → bottom-up.json の並び → それ以外 の順
  function keyOrder(d) {
    const keys = [...new Set(d.stocks.map((s) => keyOf(s, d.groups)))];
    const byCode = new Map(d.stocks.map((s) => [s.code, keyOf(s, d.groups)]));
    const base = [...new Set(listOrder.map((c) => byCode.get(c)).filter(Boolean))];
    let local = null;
    try { local = JSON.parse(ls.get(ORDER_KEY) || 'null'); } catch (e) { /* 壊れていたら無視 */ }
    // 端末に保存した古い並びには後から足した列が無い。そのままだと右端に付くので、サイトの並びで右隣にある列の左へ差し込む
    if (local && !local.includes('g:セキュリティ銘柄') && base.includes('g:セキュリティ銘柄') && local.includes('3110')) {
      local = local.filter((k) => k !== '657A');
      local.splice(local.indexOf('3110'), 0, '657A', 'g:セキュリティ銘柄');   // 本人の指定(2026-12-16):HiJoJo・セキュリティ銘柄・日東紡 の順
    }
    return [...new Set([...(local || []), ...base, ...keys])].filter((k) => keys.includes(k));
  }
  function applyOrder(d) {
    const rank = new Map(keyOrder(d).map((k, i) => [k, i]));
    const pos = new Map(d.stocks.map((s, i) => [s, i]));
    d.stocks = [...d.stocks].sort((a, b) => (rank.get(keyOf(a, d.groups)) - rank.get(keyOf(b, d.groups))) || pos.get(a) - pos.get(b));
    return d;
  }
  function move(key, dir) {
    const d = last[0], keys = keyOrder(d), i = keys.indexOf(key), j = i + dir;
    if (i < 0 || j < 0 || j >= keys.length) return;
    [keys[i], keys[j]] = [keys[j], keys[i]];
    ls.set(ORDER_KEY, JSON.stringify(keys));
    applyOrder(d);
    render(...last);
  }
  // 端末の並びを銘柄コードの並びに直す(まとめ列は bottom-up.json での構成銘柄の順のまま)
  function codesFor(d) {
    const keys = keyOrder(d), out = [];
    for (const k of keys) {
      if (!k.startsWith('g:')) { out.push(k); continue; }
      const m = d.stocks.filter((s) => keyOf(s, d.groups) === k).map((s) => s.code);
      m.sort((a, b) => (listOrder.indexOf(a) + 1 || 1e9) - (listOrder.indexOf(b) + 1 || 1e9));
      out.push(...m);
    }
    return [...out, ...listOrder.filter((c) => !out.includes(c))];   // 表に出ない銘柄(米国株など)は後ろに残す
  }
  const b64dec = (b) => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\n/g, '')), (c) => c.charCodeAt(0)));
  const b64enc = (s) => { let bin = ''; for (const x of new TextEncoder().encode(s)) bin += String.fromCharCode(x); return btoa(bin); };
  async function commitOrder(codes) {
    const api = `https://api.github.com/repos/${REPO}/contents/${LIST_PATH}`;
    const h = { Authorization: 'Bearer ' + token(), Accept: 'application/vnd.github+json' };
    for (let t = 0; t < 3; t++) {
      const r = await fetch(api + '?ref=main&t=' + Date.now(), { headers: h, cache: 'no-store' });
      if (!r.ok) throw Error('GitHub API ' + r.status);
      const j = await r.json(), data = JSON.parse(b64dec(j.content));
      data.timeseries_order = codes;
      const put = await fetch(api, { method: 'PUT', headers: h, body: JSON.stringify({
        message: 'Reorder attention columns (browser)', branch: 'main', sha: j.sha,
        content: b64enc(JSON.stringify(data, null, 2) + '\n') }) });
      if (put.status === 409 || put.status === 422) continue;   // 他の更新と衝突 → 取り直す
      if (!put.ok) throw Error('GitHub API ' + put.status);
      return;
    }
    throw Error('衝突が続きました');
  }
  function setEditing(on) {
    editing = on;
    const b = root.querySelector('.ts-edit');
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', String(on));
    b.textContent = on ? '並べ替え中' : '並べ替え';
    root.querySelector('.ts-editbar').hidden = !on;
    root.querySelector('.ts-editmsg').textContent = editMsg || '銘柄名の上の ◀ ▶ で列を動かします。'
      + (token() ? '「完了」でサイトの並び(bottom-up.json)に保存します。' : 'GitHub連携が未設定なので、並びはこの端末にだけ保存されます。');
    if (last) render(...last);
  }
  root.querySelector('.ts-edit').addEventListener('click', () => { editMsg = ''; setEditing(!editing); });
  root.querySelector('.ts-reset').addEventListener('click', () => { ls.del(ORDER_KEY); if (last) { applyOrder(last[0]); render(...last); } });
  root.querySelector('.ts-done').addEventListener('click', async () => {
    if (!token() || !ls.get(ORDER_KEY) || !last) { editMsg = ''; setEditing(false); return; }
    const codes = codesFor(last[0]);
    root.querySelector('.ts-editmsg').textContent = '保存中…';
    try {
      await commitOrder(codes);
      listOrder = codes;   // サイトの反映(数分)を待つ間も、この並びで見せる
      editMsg = ''; setEditing(false);
      root.querySelector('.ts-status').textContent += '・並びを保存しました（サイトへの反映は数分後）';
    } catch (e) {
      editMsg = '保存できませんでした（' + e.message + '）。並びはこの端末には残っています。';
      setEditing(true);
    }
  });

  // ---- 目標株価(本人の指示 2026-12-27「事前に設定した株価に到達したら、今の新高値みたいな感じで左側に移りつつなんか目立つような処理」) ----
  // bottom-up.json の items に alert_price(円・米国株はドル)・alert_dir(up=以上 / down=以下)・alert_set(設定日)を持つ。
  // 設定日以降の終値(当日は前引け概算・始値)が目標に届いた日があれば、表の範囲(20営業日)にあるあいだ一番左へ出して桃色で目立たせる。
  let alerts = new Map(), listData = null;
  function loadAlerts(list) {
    alerts = new Map();
    for (const x of (list.items || [])) {
      const v = Number(x.alert_price);
      if (x.code && v > 0) alerts.set(String(x.code).toUpperCase(), { price: v, dir: x.alert_dir === 'down' ? 'down' : 'up', since: x.alert_set || '' });
    }
  }
  const reached = (a, v) => v != null && (a.dir === 'down' ? v <= a.price : v >= a.price);
  // 表の各日の終値を、直近の終値と前日比からさかのぼって出す
  function closesOf(s, n) {
    const c = new Array(n).fill(null);
    if (s.close == null || !s.p) return c;
    c[n - 1] = s.close;
    for (let i = n - 1; i > 0; i--) c[i - 1] = c[i] != null && s.p[i] != null ? c[i] / (1 + s.p[i] / 100) : null;
    return c;
  }
  // 到達した日(Set)。live(前引け・始値の行)は日本株だけ
  function tgtDays(s, d, live) {
    const a = alerts.get(s.code), out = new Set();
    if (!a) return out;
    const c = closesOf(s, d.dates.length);
    d.dates.forEach((dt, i) => { if (dt >= a.since && reached(a, c[i] != null ? Math.round(c[i] * 10) / 10 : null)) out.add(dt); });
    if (live && !live.morning && !s.us && live.p && live.p[s.code] != null && s.close && live.date >= a.since && reached(a, s.close * (1 + live.p[s.code] / 100))) out.add(live.date);
    return out;
  }
  const tgtText = (s, a) => (s.us ? '$' : '') + a.price.toLocaleString('ja-JP', { maximumFractionDigits: 2 }) + (a.dir === 'down' ? '以下' : '');

  // ---- 銘柄の追加・目標株価の設定(本人の指示 2026-12-27「注目銘柄タブの方に直接、銘柄を追加する機能」) ----
  // 保存は並べ替えと同じ GitHub トークン(kabulog_gh_token)で bottom-up.json に直接コミットする。
  // 新しい銘柄の株価は次の自動更新(平日夕方)から表に出る。既にある銘柄なら目標株価とまとめ列だけ書き換える
  const addBar = root.querySelector('.ts-addbar');
  const q = (sel) => addBar.querySelector(sel);
  let names = null;   // コード→{n:銘柄名, c:直近終値}。期間騰落率の株価ファイル(約1,300銘柄)から引く
  function loadNames() {
    if (names) return Promise.resolve(names);
    return get('./data_period/prices.json').then((j) => {
      names = new Map();
      for (const [code, s] of Object.entries(j.stocks || {})) names.set(code, { n: s.n, c: s.c ? s.c[s.c.length - 1] : null });
      return names;
    }).catch(() => (names = new Map()));
  }
  const addMsg = (t, err) => { const m = q('.add-msg'); m.textContent = t; m.classList.toggle('err', !!err); };
  function fillGroups() {
    const sel = q('.add-grp');
    sel.replaceChildren(el('option', '', 'なし（単独の列）'));
    sel.options[0].value = '';
    for (const g of ((listData && listData.timeseries_groups) || [])) {
      if (g.us) continue;
      const o = el('option', '', g.label || g.theme);
      o.value = g.theme;
      sel.append(o);
    }
  }
  function onCode() {
    const code = q('.add-code').value.trim().toUpperCase();
    const item = ((listData && listData.items) || []).find((x) => String(x.code).toUpperCase() === code);
    const hint = q('.add-hint');
    if (item) {
      q('.add-name').value = item.name;
      hint.textContent = '登録済み：まとめ列とメモを更新します';
    } else {
      hint.textContent = '';
      loadNames().then((m) => { const r = m.get(code); if (r && q('.add-code').value.trim().toUpperCase() === code) { if (!q('.add-name').value.trim()) q('.add-name').value = r.n; } });
    }
  }
  q('.add-code').addEventListener('input', onCode);

  // ---- 銘柄名の予測変換(本人の指示 2026-12-29「銘柄名を入れたら予測変換から入力できるように」) ----
  // 候補は docs/data_names/stocks.json(build_stock_names.py が作る。JPXの上場銘柄一覧＋株探の略称)。
  // ひらがなはカタカナに、全角英数は半角にそろえて部分一致。コードの先頭一致でも出る。選ぶとコードと名前(略称があれば略称)が入る
  let nameList = null;
  const kana = (t) => t.normalize('NFKC').toLowerCase().replace(/[\u3041-\u3096]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 0x60)).replace(/\s+/g, '');
  function loadNameList() {
    if (nameList) return Promise.resolve(nameList);
    return get('./data_names/stocks.json').then((j) => (nameList = (j.stocks || []).map(([c, n, a]) => ({ c, n, a, k: kana(n + ' ' + (a || '')) }))))
      .catch(() => (nameList = []));
  }
  const ac = q('.add-ac'), nameIn = q('.add-name');
  let acRows = [], acOn = -1;
  function acClose() { ac.hidden = true; nameIn.setAttribute('aria-expanded', 'false'); acRows = []; acOn = -1; }
  function acMark() { [...ac.children].forEach((li, i) => li.classList.toggle('on', i === acOn)); if (acOn >= 0) ac.children[acOn].scrollIntoView({ block: 'nearest' }); }
  function acPick(r) {
    q('.add-code').value = r.c;
    onCode();
    nameIn.value = r.a || r.n;
    acClose();
    q('.add-grp').focus();
  }
  function acShow() {
    const t = kana(nameIn.value);
    if (!t || !nameList) return acClose();
    const T = t.toUpperCase(), hit = [];
    for (const r of nameList) {
      // 並び：略称か正式名が入力どおり → 先頭一致 → 途中一致 → コード一致。同じ段では株探の略称がある(よく売買される)銘柄、短い名前を先に
      const i = r.k.indexOf(t);
      const exact = kana(r.a || '') === t || kana(r.n) === t;
      if (i >= 0) hit.push([exact ? -1 : i === 0 ? 0 : 1, r.a ? 0 : 1, r.n.length, r]);
      else if (r.c.startsWith(T)) hit.push([2, 0, 0, r]);
    }
    hit.sort((x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2]);
    acRows = hit.slice(0, 12).map((h) => h[3]);
    if (!acRows.length) return acClose();
    ac.replaceChildren(...acRows.map((r) => {
      const li = el('li');
      li.setAttribute('role', 'option');
      li.append(el('span', 'c', r.c), el('span', '', r.n));
      if (r.a) li.append(el('span', 'a', r.a));
      li.addEventListener('mousedown', (e) => { e.preventDefault(); acPick(r); });
      return li;
    }));
    acOn = -1; ac.hidden = false; nameIn.setAttribute('aria-expanded', 'true');
  }
  nameIn.addEventListener('input', () => { if (nameList) acShow(); else loadNameList().then(acShow); });
  nameIn.addEventListener('keydown', (e) => {
    if (e.isComposing || ac.hidden) return;
    if (e.key === 'ArrowDown') { acOn = (acOn + 1) % acRows.length; acMark(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { acOn = (acOn - 1 + acRows.length) % acRows.length; acMark(); e.preventDefault(); }
    else if (e.key === 'Enter') { acPick(acRows[acOn >= 0 ? acOn : 0]); e.preventDefault(); }
    else if (e.key === 'Escape') acClose();
  });
  nameIn.addEventListener('blur', () => setTimeout(acClose, 150));
  root.querySelector('.ts-add').addEventListener('click', () => {
    const on = addBar.hidden;
    addBar.hidden = !on;
    root.querySelector('.ts-add').setAttribute('aria-expanded', String(on));
    if (on) { fillGroups(); loadNames(); loadNameList(); addMsg(token() ? '' : 'GitHub連携が未設定なので保存できません。銘柄名の横の ● → メモ画面の「GitHub連携」でトークンを入れてください。', !token()); q('.add-code').focus(); }
  });
  q('.add-close').addEventListener('click', () => { addBar.hidden = true; root.querySelector('.ts-add').setAttribute('aria-expanded', 'false'); });
  async function commitList(edit, message) {
    const api = `https://api.github.com/repos/${REPO}/contents/${LIST_PATH}`;
    const h = { Authorization: 'Bearer ' + token(), Accept: 'application/vnd.github+json' };
    for (let t = 0; t < 3; t++) {
      const r = await fetch(api + '?ref=main&t=' + Date.now(), { headers: h, cache: 'no-store' });
      if (!r.ok) throw Error('GitHub API ' + r.status);
      const j = await r.json(), data = JSON.parse(b64dec(j.content));
      edit(data);
      const put = await fetch(api, { method: 'PUT', headers: h, body: JSON.stringify({
        message, branch: 'main', sha: j.sha, content: b64enc(JSON.stringify(data, null, 2) + '\n') }) });
      if (put.status === 409 || put.status === 422) continue;
      if (!put.ok) throw Error('GitHub API ' + put.status);
      return data;
    }
    throw Error('衝突が続きました');
  }
  q('.add-save').addEventListener('click', async () => {
    const code = q('.add-code').value.trim().toUpperCase(), name = q('.add-name').value.trim();
    const grp = q('.add-grp').value, memo = q('.add-memo').value.trim();
    if (!/^\d[0-9A-Z]{3}$/.test(code) && !/^[A-Z][A-Z0-9.]{0,7}$/.test(code)) return addMsg('コードは東証の4桁(例 5401)か米国のティッカー(例 NVDA)で入れてください。', true);
    if (!name) return addMsg('銘柄名を入れてください（コードから自動で入らない銘柄があります）。', true);
    if (!token()) return addMsg('GitHub連携が未設定なので保存できません。', true);
    const today = tokyoToday();
    let isNew = false;
    addMsg('保存中…');
    q('.add-save').disabled = true;
    try {
      const data = await commitList((data) => {
        data.items = data.items || [];
        let item = data.items.find((x) => String(x.code).toUpperCase() === code);
        if (!item) {
          isNew = true;
          item = { name, code, approach: '', theme: '', bullish: memo, bearish: '', facts: '', next_check: '',
            source_url: /^\d/.test(code) ? `https://kabutan.jp/stock/?code=${code}` : `https://us.kabutan.jp/stocks/${code}`,
            source_note: `本人が注目銘柄タブの「＋追加」から登録（${today}）`, recorded_at: today, checked_at: '', listed_from: '', listing_source_url: '' };
          data.items.push(item);
          data.timeseries_order = data.timeseries_order || [];
          if (!data.timeseries_order.map((c) => String(c).toUpperCase()).includes(code)) data.timeseries_order.push(code);
        } else if (memo) item.bullish = [item.bullish, memo].filter(Boolean).join('\n');
        if (grp) {
          const g = (data.timeseries_groups || []).find((x) => x.theme === grp);
          if (g && Array.isArray(g.codes)) { if (!g.codes.map((c) => String(c).toUpperCase()).includes(code)) g.codes.push(code); }
          else if (g) item.theme = grp;
        }
        data.updated = today;
      }, (isNew ? 'Add ' : 'Update ') + code + ' to attention list (browser)');
      listData = data;
      loadAlerts(data);
      if (last) render(...last);
      addMsg(isNew ? `${name}（${code}）を追加しました。株価は次の自動更新（平日夕方）から表に出ます。` : `${name}（${code}）を更新しました。`);
      for (const s of ['.add-code', '.add-name', '.add-memo']) q(s).value = '';
      q('.add-hint').textContent = '';
    } catch (e) {
      addMsg('保存できませんでした（' + e.message + '）。', true);
    } finally { q('.add-save').disabled = false; }
  });

  const mean = (a) => { const v = a.filter((x) => x != null); return v.length ? Math.round(v.reduce((x, y) => x + y, 0) / v.length * 100) / 100 : null; };
  const fmt = (v) => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2);

  // 表に並べる列を作る。まとめ対象のテーマは最初の銘柄の位置に「まとめ列」を置き、開いていれば構成銘柄を続ける
  // athFirst = その日(一番上の行の日)に上場来高値を更新した銘柄のコード。まとめ列からも抜いて一番左に並べる(本人の指示 2026-12-17)。
  // 並びは timeseries_order のまま。並べ替え中は使わない(保存する並びが崩れないように)
  function columns(d, athFirst) {
    const first = athFirst && athFirst.size ? d.stocks.filter((s) => athFirst.has(s.code)) : [];
    if (first.length) d = { ...d, stocks: d.stocks.filter((s) => !athFirst.has(s.code)) };
    const gmap = new Map((d.groups || []).map((g) => [g.theme, g.label || g.theme]));
    const gsort = new Map((d.groups || []).map((g) => [g.theme, g.sort || '']));
    const members = new Map();
    for (const s of d.stocks) { const g = groupOf(s, d.groups); if (g) { if (!members.has(g)) members.set(g, []); members.get(g).push(s); } }
    // sort:"tv" のまとめ列は、開いたときの構成銘柄を20日平均売買代金の多い順に並べる(毎日の数字で並び替わる)
    for (const [t, m] of members) if (gsort.get(t) === 'tv') m.sort((a, b) => (b.tv ?? -1) - (a.tv ?? -1));
    // まとめ列は全部右端に寄せる(本人の指示 2026-12-07)。まとめ列どうしの順は並べ替えの順のまま。
    // inplace:true のまとめ列(セキュリティ銘柄)だけは並び順の位置に置く(本人の指示 2026-12-16)
    const cols = [], gcols = [], done = new Set();
    for (const s of d.stocks) {
      const gk = groupOf(s, d.groups), m = gk ? members.get(gk) : null;
      // 銘柄を codes で指定したまとめ列(遠材料など)は、表に出る銘柄が1つでもまとめ列にする(本人の指示 2026-12-07)
      const fixed = gk && (d.groups || []).some((g) => g.theme === gk && (Array.isArray(g.codes) || g.us));
      if (!m || (m.length < 2 && !fixed)) { cols.push({ kind: 'stock', s }); continue; }
      if (done.has(gk)) continue;
      done.add(gk);
      const isOpen = isOpenGroup(gk, d.groups);
      const to = (d.groups || []).some((g) => g.theme === gk && g.inplace) ? cols : gcols;
      to.push({ kind: 'group', theme: gk, label: gmap.get(gk), m, isOpen });
      if (isOpen) for (const x of m) to.push({ kind: 'stock', s: x, member: true });
    }
    // last:true のまとめ列(アーカイブ)は、開いた構成銘柄ごと一番右に回す(本人の指示 2026-12-18)
    const isLast = (c) => c.kind === 'group' ? (d.groups || []).some((g) => g.theme === c.theme && g.last) : c.member && (d.groups || []).some((g) => g.last && g.theme === groupOf(c.s, d.groups));
    // right:true のまとめ列(いい会社)は、アーカイブを除いた一番右に回す(本人の指示 2026-12-19)
    const isRight = (c) => c.kind === 'group' ? (d.groups || []).some((g) => g.theme === c.theme && g.right) : c.member && (d.groups || []).some((g) => g.right && g.theme === groupOf(c.s, d.groups));
    const tail = gcols.filter(isLast), right = gcols.filter((c) => !isLast(c) && isRight(c));
    return first.map((s) => ({ kind: 'stock', s, athFirst: true })).concat(cols, gcols.filter((c) => !isLast(c) && !isRight(c)), right, tail);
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
    const b = el('span', 'athb', '上場来高値');        // 1行に収める(本人の指示 2026-12-17)。半年以上ぶりは点滅と見出しの説明で分かる
    if (hits.some((h) => h.e.long)) b.title = '半年以上ぶりの上場来高値';
    th.append(b);
  }

  // ---- 10列ずつのページ ----
  // 開いたまとめ列の構成銘柄も1列と数える。画面が狭くて10列が収まらないときは、収まるまで列を減らす
  // (本人の指示 2026-12-19「画面一覧に収まるように」。前は開いた構成銘柄を数えず、1ページ目が16列になってはみ出していた)
  const NARROW = () => window.matchMedia('(max-width:640px)').matches;
  const PER = 10;
  let per = PER;
  // 開いたまとめ列がある画面だけは、幅に収まるなら10列を超えてよい(次のページへ送ると、開いた瞬間に列ごと消えて見える。本人の指摘 2026-12-21)
  const CAP = 18;
  let cap = CAP;
  let follow = null;         // 今押したまとめ列。別のページに移っても、そのページを表示する
  let page = 0, pages = 1;   // 開くたびに1ページ目から
  // 列を減らして描き直すとき、今のページの先頭の列が載るページへ移る(前はページ番号のまま中身がずれ、銘柄が飛んだり二重に出たりした・2026-12-31)
  let anchor = null, settled = false;
  const colKey = (c) => `${c.kind || ''}:${c.theme || ''}:${(c.s && c.s.code) || ''}:${c.member ? 1 : 0}`;
  // 全ページを一度描いて、一番幅を取るページに合わせて列数を決めておく(ページをめくるたびに列数とページ数が変わらないように・2026-12-31)
  // さらに、全部の列を一度並べて各列の幅を測り、ページは「画面の幅に収まるだけ」詰める(スマホで右に空きが残らないように)
  let colW = null, room = 0, measuring = false;
  function measure() {
    const wrap = root.querySelector('.ts-wrap');
    measuring = true; render(...last); measuring = false;
    const t = wrap.querySelector('.ts-table'), row = t && [...t.tHead.rows].find((r) => r.querySelector('.ts-name'));
    colW = null;
    if (!row || row.cells.length - 1 !== lastCols.length) return;
    colW = new Map(lastCols.map((c, i) => [colKey(c), row.cells[i + 1].getBoundingClientRect().width]));
    room = wrap.clientWidth - row.cells[0].getBoundingClientRect().width - 2;
  }
  function settle() {
    if (!last || editing || !root.querySelector('.ts-wrap').clientWidth) return;
    per = PER; cap = CAP;   // 測る前の描き直しで減った列数を戻す(幅で詰めるので、ここでは減らさない)
    measure();
    for (let p = 0; p < pages; p++) { page = p; render(...last); }
    page = 0; render(...last);
  }
  let lastCols = [];
  const pager = el('div', 'ts-pager');
  const prevB = el('button', 'pg-prev', '◀'), nextB = el('button', 'pg-next', ''), info = el('span', 'pg-info', '');
  prevB.type = nextB.type = 'button';
  prevB.setAttribute('aria-label', '前のページ');
  pager.append(prevB, info, nextB);
  root.querySelector('.ts-head').insertBefore(pager, root.querySelector('.ts-add'));
  function go(n) {
    if (!last || pages < 2) return;
    page = (n + pages) % pages;          // 最後のページの次は1ページ目に戻る(ボタン1個で回せるように)
    render(...last);
    root.querySelector('.ts-wrap').scrollLeft = 0;
  }
  prevB.addEventListener('click', () => go(page - 1));
  nextB.addEventListener('click', () => go(page + 1));
  function syncPager() {
    pager.hidden = pages < 2;
    if (pages < 2) return;
    info.textContent = NARROW() ? `${page + 1}/${pages}` : `${page + 1} / ${pages}ページ`;   // スマホは短く(2026-12-31)
    info.title = `1ページ最大${per}列（開いたまとめ列の構成銘柄も1列と数える。開いたまとめ列は画面に収まるなら超えてよい。収まらなければ列を減らす）`;
    nextB.textContent = page + 1 < pages ? '次へ ▶' : '最初へ ▶';
    nextB.setAttribute('aria-label', page + 1 < pages ? '次のページ' : '1ページ目に戻る');
  }

  // 上場来高値を更新してから5営業日(更新日を含む)は銘柄名を光らせる(本人の指示 2026-12-07・Bの案)。
  // 一番新しい日の更新は markName が金色にするので、ここはそれより前の4営業日分
  const RECENT = 5;
  function markRecent(th, list, days, liveObj) {
    if (th.classList.contains('ath-name')) return;
    let best = null;
    days.forEach((dt, k) => {
      if (k === 0 || best) return;     // k=0 は一番新しい日(markName の担当)
      for (const s of list) { const e = athOf(s.code, dt, liveObj && dt === liveObj.date ? liveObj : null); if (e) { best = { k, dt, s, e }; break; } }
    });
    if (!best) return;
    th.classList.add('ath-recent');
    const b = el('span', 'athb recent', '上場来高値');      // 何営業日前かは書かない(本人の指示 2026-12-17)。押さえたいときは見出しの説明に出る
    th.append(b);
    th.title = (th.title ? th.title + ' / ' : '') + `${best.s.name}：${best.dt}（${best.k}営業日前）に上場来高値を更新（前回の高値は ${best.e.prev}${best.e.long ? '・半年以上ぶり' : ''}）`;
  }

  // まとめ列の中の銘柄が上場来高値を更新したら、そのまとめ列を開くまで「NEW」を付けて目立たせる(本人の指示 2026-12-07)。
  // 見たかどうかは端末ごとに覚える(開いた時点で表に出ている更新を全部既読にする)
  const SEEN_KEY = 'attention-ts-grp-seen';
  function markGroupNew(th, c, days, liveObj) {
    // アーカイブ(last:true)には付けない。更新した当日は銘柄ごと一番左に出るので、それだけで目につく(本人の指示 2026-12-18)
    if ((last[0]?.groups || []).some((g) => g.theme === c.theme && g.last)) return;
    const ids = [], who = [];
    for (const dt of days) for (const s of c.m) {
      const e = athOf(s.code, dt, liveObj && dt === liveObj.date ? liveObj : null);
      if (e) { ids.push(s.code + ':' + dt); who.push(`${s.name}（${dt}${e.long ? '・半年以上ぶり' : ''}）`); }
    }
    let seen = {};
    try { seen = JSON.parse(ls.get(SEEN_KEY) || '{}') || {}; } catch (e) { /* 壊れていたら作り直す */ }
    if (c.isOpen) {
      if (ids.length) { seen[c.theme] = ids; ls.set(SEEN_KEY, JSON.stringify(seen)); }
      return;
    }
    const old = new Set(seen[c.theme] || []);
    const fresh = ids.map((id, i) => [id, who[i]]).filter(([id]) => !old.has(id));
    if (!fresh.length) return;
    th.classList.add('grp-new');
    const b = el('span', 'grpnew', `NEW 新高値${fresh.length > 1 ? ' ' + fresh.length : ''}`);
    th.prepend(b);
    th.title = (th.title ? th.title + ' / ' : '') + '開くまで表示：上場来高値を更新 ' + fresh.map((x) => x[1]).join('、');
  }

  // 見出しの3段目:3か月前比/6か月前比/年初来/2年前比/3年前比を ◀ ▶ で切り替える(本人の依頼 2026-12-21)。
  // 基準日の終値は data_groups/attention_long.json(fetch_attention_long.py が毎日書く)。比べる相手は表の株価(直近の終値)
  const RET = [['m3', '3か月前比'], ['m6', '6か月前比'], ['ytd', '年初来'], ['y2', '2年前比'], ['y3', '3年前比']];
  const RET_KEY = 'attention-ts-ret';
  let retKey = ls.get(RET_KEY) || 'ytd';
  if (!RET.some((r) => r[0] === retKey)) retKey = 'ytd';
  let longBase = {};
  // 3段目のラベルを押すと、その期間の騰落率で列を並べ替える(本人の依頼 2026-12-31)。押すたびに 高い順 → 低い順 → 元の並び。
  // まとめ列は構成銘柄の単純平均で並べ、開いた構成銘柄はまとめ列のすぐ右で高い順(低い順)に並べる。値が無い列(—)は右端。
  // 並べ替え中は新高値の銘柄を左に寄せる扱いより、この並べ替えを優先する(AIが決めた)
  const SORT_KEY = 'attention-ts-retsort';
  let retSort = ls.get(SORT_KEY) || '';
  if (!['', 'desc', 'asc'].includes(retSort)) retSort = '';
  function sortByRet(cols) {
    if (!retSort || editing) return cols;
    const dir = retSort === 'asc' ? 1 : -1;
    const v = (c) => c.kind === 'group' ? mean(c.m.map(retOf)) : retOf(c.s);
    const cmp = (a, b) => { const x = v(a), y = v(b); if (x == null || y == null) return (x == null) - (y == null); return (x - y) * dir; };
    const blocks = [];
    for (const c of cols) { if (c.member && blocks.length) blocks[blocks.length - 1].push(c); else blocks.push([c]); }
    return blocks.map((b) => [b[0], ...b.slice(1).sort(cmp)]).sort((a, b) => cmp(a[0], b[0])).flat();
  }
  const retOf = (s) => {
    const b = (longBase[s.code] || {})[retKey];
    return b && b[1] && s.close ? Math.round((s.close / b[1] - 1) * 1000) / 10 : null;
  };
  const retText = (v) => v == null ? '—' : (v > 0 ? '+' : '') + (Math.abs(v) >= 100 ? Math.round(v) : v.toFixed(1)) + '%';
  const retTint = (v) => v == null ? '' : tint(v / 8);     // ±48%で最大の濃さ(前日比の±6%と同じ色の段階)
  function retCell(v, cls, title) {
    const th = el('th', cls, retText(v));
    const bg = retTint(v);
    if (bg) th.style.backgroundImage = `linear-gradient(${bg},${bg})`;
    if (title) th.title = title;
    return th;
  }

  function render(d, live) {
    last = [d, live];
    const liveRow = live && live.date > d.dates[d.dates.length - 1];
    const topDate = liveRow ? live.date : d.dates[d.dates.length - 1];
    const allDays = [...(liveRow ? [live.date] : []), ...d.dates];
    const recentDays = [...(liveRow ? [live.date] : []), ...d.dates.slice().reverse()].slice(0, RECENT);   // 新しい順
    const topHits = (list) => list.map((s) => ({ name: s.name, e: athOf(s.code, topDate, liveRow ? live : null) })).filter((h) => h.e);
    root.querySelector('.ts-status').textContent =
      `${d.dates[0].slice(5).replace('-', '/')}〜${d.dates[d.dates.length - 1].slice(5).replace('-', '/')}・${d.stocks.length}銘柄`;
    const athFirst = editing ? null : new Set(d.stocks.filter((s) => athOf(s.code, topDate, liveRow ? live : null)).map((s) => s.code));
    // 目標株価に届いた銘柄も一番左へ(新高値と同じ扱い)
    const tgt = new Map(d.stocks.filter((s) => alerts.has(s.code)).map((s) => [s.code, tgtDays(s, d, liveRow ? live : null)]));
    if (athFirst) for (const [code, days] of tgt) if (days.size) athFirst.add(code);
    const allCols = sortByRet(columns(d, retSort && !editing ? null : athFirst));
    // 10列ずつのページに分ける(本人の指示 2026-12-07。2026-12-20から開いた構成銘柄も1列と数え、画面に収まらなければ列を減らす)。
    // 並べ替え中はページをまたいで動かせるよう全部出す
    // まとめ列と開いた構成銘柄はひとかたまりにして、ページをまたがせない(1ページに収まらないほど大きいときだけ分ける)
    const pageOf = [];
    let pg = 0, used = 0, whole = false, usedW = 0;
    const byW = !!(colW && room > 0), wOf = (c) => (colW && colW.get(colKey(c))) || 60;
    for (let i = 0; i < allCols.length; i++) {
      if (!allCols[i].member) {
        let n = 1;
        while (allCols[i + n] && allCols[i + n].member) n++;
        const most = Math.max(per, cap);
        const blockW = byW ? allCols.slice(i, i + n).reduce((a, c) => a + wOf(c), 0) : 0;
        if (used > 0 && n <= most && used + n > most) { pg++; used = 0; usedW = 0; }
        else if (used >= per && n === 1) { pg++; used = 0; usedW = 0; }
        else if (byW && used > 0 && usedW + blockW > room && blockW <= room) { pg++; used = 0; usedW = 0; }   // 1画面に収まらない大きなかたまりは、今のページの空きから詰める
        whole = n > 1 && used + n <= most && (!byW || usedW + blockW <= room || used === 0 && blockW <= room);
      }
      if (!whole && (used >= per || (byW && used > 0 && usedW + wOf(allCols[i]) > room))) { pg++; used = 0; usedW = 0; }
      used++; usedW += byW ? wOf(allCols[i]) : 0;
      pageOf.push(pg);
    }
    pages = editing || measuring ? 1 : Math.max(1, (pageOf[pageOf.length - 1] ?? 0) + 1);
    if (follow != null && !editing) {
      const at = allCols.findIndex((c) => c.kind === 'group' && c.theme === follow);
      if (at >= 0) page = pageOf[at];
    }
    if (anchor != null && !editing) {
      const at = allCols.findIndex((c) => colKey(c) === anchor);
      if (at >= 0) page = pageOf[at];
      anchor = null;
    }
    if (page >= pages) page = pages - 1;
    const cols = editing || measuring ? allCols : allCols.filter((c, i) => pageOf[i] === page);
    lastCols = cols;
    syncPager();
    const table = el('table', 'ts-table');
    const thead = table.createTHead();
    const r1 = thead.insertRow(), rp = thead.insertRow(), rr = thead.insertRow(), head = thead.insertRow();
    r1.className = 'tvrow';
    rp.className = 'pxrow';
    rr.className = 'retrow';
    head.className = 'nmrow';
    const tv0 = el('th', 'ts-date tvl');
    tv0.append(el('span', '', '売買代金'), el('small', '', '20日平均'));
    r1.append(tv0);
    const midday = liveRow && !live.morning;
    const atOpen = midday && live.stage === 'open', atNow = midday && live.stage === 'now';
    const px0 = el('th', 'ts-date tvl', atOpen ? '株価(始値・仮)' : atNow ? '株価(現在値)' : midday ? '株価(前引け概算)' : '株価');
    px0.title = atOpen ? `当日の始値（仮の値。前引け・終値で置き換わる。取得 ${live.as_of}）`
      : atNow ? `現在値から計算（Yahoo!ファイナンス・取得 ${live.as_of}）`
      : midday ? `前引け時点の前日比から計算（取得 ${live.as_of}）`
      : liveRow ? `日本株は ${d.dates[d.dates.length - 1]} の終値、米国株は最新の終値（取得 ${live.as_of}）`
      : `${d.dates[d.dates.length - 1]} の終値`;
    rp.append(px0);
    const rl = el('th', 'ts-date tvl retl'), ri = RET.findIndex((r) => r[0] === retKey);
    const step = (dir) => { retKey = RET[(ri + dir + RET.length) % RET.length][0]; ls.set(RET_KEY, retKey); render(...last); };
    const rbtn = (t, lab, dir) => { const b = el('button', 'retbtn', t); b.type = 'button'; b.setAttribute('aria-label', lab); b.addEventListener('click', (e) => { e.stopPropagation(); step(dir); }); return b; };
    const lab = el('button', 'retlab' + (retSort ? ' on' : ''), RET[ri][1] + (retSort === 'desc' ? '▼' : retSort === 'asc' ? '▲' : ''));
    lab.type = 'button';
    lab.title = retSort === 'desc' ? '高い順に並べています。押すと低い順' : retSort === 'asc' ? '低い順に並べています。押すと元の並び' : '押すとこの期間の騰落率が高い順に並べ替え';
    lab.addEventListener('click', (e) => { e.stopPropagation(); retSort = retSort === '' ? 'desc' : retSort === 'desc' ? 'asc' : ''; ls.set(SORT_KEY, retSort); page = 0; render(...last); });
    rl.append(rbtn('◀', '前の期間', -1), lab, rbtn('▶', '次の期間', 1));
    rl.title = `${RET[ri][1]}：直近の終値 ÷ 基準日の終値 − 1（分割補正済み・配当なし）。` +
      (retKey === 'ytd' ? '基準日は前年最後の取引日。' : '基準日は暦でさかのぼった日（その日が休みなら直前の取引日）。') +
      '基準日より後に上場した銘柄は、IPOのときに公開価格で買ったとみなして公開価格（分割調整済み）から計算し、「IPO」と小さく付ける（海外株などで公開価格が分からなければ —）。期間の名前を押すと高い順・低い順に並べ替え。前引け・始値の行が出ていても、ここは直近の終値で計算。◀ ▶ で 3か月・6か月・年初来・2年・3年 を切り替え';
    rr.append(rl);
    head.append(el('th', 'ts-date', '日付'));
    // 列を動かすボタン(並べ替え中だけ)
    const keys = editing ? keyOrder(d) : [];
    const mover = (key) => {
      const box = el('div', 'mv'), i = keys.indexOf(key);
      for (const [dir, t, lab] of [[-1, '◀', '左へ'], [1, '▶', '右へ']]) {
        const b = el('button', '', t);
        b.type = 'button';
        b.setAttribute('aria-label', lab);
        b.disabled = i + dir < 0 || i + dir >= keys.length;
        b.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); move(key, dir); });
        box.append(b);
      }
      return box;
    };
    for (const c of cols) {
      if (c.kind === 'group') {
        r1.append(el('th', 'tv grp', ''));          // まとめ列の売買代金は出さない(本人の指示 2026-12-17「合計する必要はない」)
        rp.append(el('th', 'grp', '—'));
        rr.append(retCell(mean(c.m.map(retOf)), 'grp', `${RET.find((r) => r[0] === retKey)[1]}（${c.m.length}銘柄の単純平均）`));
        const th = el('th', 'ts-name grp' + (c.isOpen ? ' open' : ''));
        if (editing) th.append(mover('g:' + c.theme));
        const btn = el('button', 'gbtn');
        btn.type = 'button';
        btn.setAttribute('aria-expanded', String(c.isOpen));
        // まとめ列の名前は「セキュリティ／銘柄」のように語の切れ目だけで改行する(本人の指示 2026-12-17)
        btn.append(el('span', 'nm', String(c.label).replace(/(.)(銘柄|関連)$/, '$1\u200b$2')), el('span', 'cd', `${c.m.length === 1 ? '1銘柄' : c.m.length + '銘柄平均'} ${c.isOpen ? '▾' : '▸'}`));
        btn.addEventListener('click', () => {
          const def = openByDefault(c.theme, d.groups), set = def ? closed : open;
          if (set.has(c.theme)) set.delete(c.theme); else set.add(c.theme);
          try { localStorage.setItem(def ? CLOSED_KEY : OPEN_KEY, JSON.stringify([...set])); } catch (e) { /* 保存できない環境 */ }
          follow = c.theme;
          render(...last);
          follow = null;
        });
        th.append(btn);
        markName(th, topHits(c.m));
        markRecent(th, c.m, recentDays, liveRow ? live : null);
        markGroupNew(th, c, allDays, liveRow ? live : null);
        head.append(th);
      } else {
        const s = c.s;
        r1.append(el('th', 'tv' + (c.member ? ' mem' : ''), yen(s.tv)));
        rp.append(el('th', c.member ? 'mem' : '', price(s, midday ? live : null)));
        { const b = (longBase[s.code] || {})[retKey];
          const rc = retCell(retOf(s), c.member ? 'mem' : '', !b ? '基準日に上場前で公開価格も分からない、または基準日の株価が無い'
            : b[2] === 'ipo' ? `${b[0]} 上場。基準日より後の上場なので、IPOのときに公開価格 ${b[1].toLocaleString('ja-JP', { maximumFractionDigits: 2 })}円（分割調整済み）で買ったとみなした騰落率`
            : `基準 ${b[0]} の終値 ${b[1].toLocaleString('ja-JP', { maximumFractionDigits: 2 })}`);
          if (b && b[2] === 'ipo') rc.append(el('small', 'ipob', 'IPO'));
          rr.append(rc); }
        const th = el('th', 'ts-name' + (c.member ? ' mem' : ''));
        if (editing && !c.member) th.append(mover(s.code));
        // 銘柄名を押すと株探のチャートタブを別タブで開く
        const a = el('a', 'stk');
        a.href = s.us && s.cur && s.cur !== 'USD' ? `https://finance.yahoo.com/quote/${encodeURIComponent(s.sym || s.code)}/`
          : s.us ? `https://us.kabutan.jp/stocks/${encodeURIComponent(s.code)}/chart`
          : `https://kabutan.jp/stock/chart?code=${encodeURIComponent(s.code)}`;
        a.target = '_blank';
        a.rel = 'noopener';
        a.draggable = false;
        const cd = el('span', 'cd', s.code);
        const dot = memoDot(s.code, s.name);
        if (dot) cd.append(dot);
        { const nm0 = s.short || String(s.name).replace(/（[^）]*）/g, '');   // 略称が無い海外株などは括弧の中を外す(2026-12-31)
          a.append(el('span', 'nm' + (s.short || nm0.length <= 7 ? ' nw' : ''), nm0), cd); }   // 見出しは略称で1行に（本人の依頼 2026-12-18）
        th.append(a);
        th.title = s.us && s.cur && s.cur !== 'USD' ? `${s.code} ${s.name}（海外株 ${s.sym}・最新は現地 ${s.us_date} の終値。Yahoo Finance を開く）`
          : s.us ? `${s.code} ${s.name}（米国株・最新は米国 ${s.us_date} の終値。米国株かぶたんのチャートを開く）`
          : `${s.code} ${s.name}（株探のチャートを開く）`;
        markName(th, topHits([s]));
        markRecent(th, [s], recentDays, liveRow ? live : null);
        { const al = alerts.get(s.code), days = tgt.get(s.code);
          if (al) {
            const hit = days && days.size, newest = hit && days.has(topDate);
            const b = el('span', 'tgtb' + (hit ? ' hit' : ''), (hit ? '目標到達 ' : '目標 ') + tgtText(s, al));
            b.title = `目標株価 ${tgtText(s, al)}（${al.dir === 'down' ? '以下' : '以上'}で到達・${al.since} に設定）` + (hit ? `\n到達した日：${[...days].sort().join('、')}` : '');
            th.append(b);
            if (hit) { th.classList.add('tgt-name'); if (newest) th.classList.add('tgt-blink'); th.title += ' / ' + b.title; }
          } }
        head.append(th);
      }
    }
    const val = (c, get) => c.kind === 'group' ? mean(c.m.map(get)) : get(c.s);
    const hitsAt = (c, date, lv) => (c.kind === 'group' ? c.m : [c.s]).map((s) => ({ name: s.name, e: athOf(s.code, date, lv) })).filter((h) => h.e);
    const markTgt = (td, c, date) => {
      if (c.kind !== 'stock' || !(tgt.get(c.s.code) || new Set()).has(date)) return;
      td.classList.add('tgt');
      td.title = (td.title ? td.title + '\n' : '') + `${c.s.name}：目標株価 ${tgtText(c.s, alerts.get(c.s.code))} に到達`;
    };
    const body = table.createTBody();
    if (live && live.date > d.dates[d.dates.length - 1]) {
      const tr = body.insertRow();
      tr.className = 'live';
      const dt = new Date(live.date + 'T00:00:00');
      const td0 = el('th', 'ts-date');
      td0.scope = 'row';
      td0.append(el('span', '', `${dt.getMonth() + 1}/${dt.getDate()}`), el('small', '', live.morning ? '米国' : live.stage === 'open' ? '始値' : live.stage === 'now' ? live.as_of.slice(11) : '前引け'));
      td0.title = live.morning ? `米国株の前夜の値動き（取得 ${live.as_of}）。日本株は寄り付き後に始値が出る`
        : live.stage === 'open' ? `始値の前日比（仮の値。前引け・終値で置き換わる。取得 ${live.as_of}${live.us_as_of ? `・米国株は ${live.us_as_of}` : ''}）`
        : live.stage === 'now' ? `${live.as_of.slice(11)} 時点の現在値の前日比（Yahoo!ファイナンス${live.delay ? `・一部 ${live.delay}分遅れ` : '・リアルタイム'}。終値で置き換わる${live.us_as_of ? `・米国株は ${live.us_as_of}` : ''}）`
        : '取得 ' + live.as_of + (live.us_as_of ? `（米国株は ${live.us_as_of}）` : '');
      tr.append(td0);
      // 米国株だけの行では、日本株を含むまとめ列は平均を出さない(米国株だけの平均になってしまうため)
      const rowVal = (c) => live.morning && c.kind === 'group' && c.m.some((s) => live.p[s.code] == null) ? null : val(c, (s) => live.p[s.code]);
      for (const c of cols) { const td = cell(rowVal(c)); if (c.kind === 'group') td.classList.add('grp'); if (c.member) td.classList.add('mem'); markAth(td, hitsAt(c, live.date, live), true); markTgt(td, c, live.date); tr.append(td); }
    }
    for (let i = d.dates.length - 1; i >= 0; i--) {
      const tr = body.insertRow();
      const dt = new Date(d.dates[i] + 'T00:00:00');
      const td0 = el('th', 'ts-date');
      td0.scope = 'row';
      td0.append(el('span', '', `${dt.getMonth() + 1}/${dt.getDate()}`), el('small', '', WD[dt.getDay()]));
      tr.append(td0);
      for (const c of cols) { const td = cell(val(c, (s) => s.p[i])); if (c.kind === 'stock' && c.s.ipo && c.s.ipo.i === i) { td.title = `上場日：初値 ${c.s.ipo.open.toLocaleString()}円 → 終値 ${c.s.ipo.close.toLocaleString()}円（前日の終値が無いので初値と比べた値）`; td.append(el('small', '', '初値比')); } if (c.kind === 'group') td.classList.add('grp'); if (c.member) td.classList.add('mem'); markAth(td, hitsAt(c, d.dates[i], null), d.dates[i] === topDate); markTgt(td, c, d.dates[i]); tr.append(td); }
    }
    const wrap = root.querySelector('.ts-wrap');
    const sl = wrap.scrollLeft, st = wrap.scrollTop;
    wrap.replaceChildren(table);
    wrap.scrollLeft = sl; wrap.scrollTop = st;
    // 画面からはみ出したら1列ずつ減らして描き直す(非表示のタブでは幅が0なので測らない)
    if (!editing && !measuring && wrap.clientWidth > 0 && table.scrollWidth > wrap.clientWidth + 1 && (per > 3 || (colW && room > 0 && cols.length > 1))) {
      if (colW && room > 0 && cols.length > 1) room -= Math.max(4, table.scrollWidth - wrap.clientWidth);   // 幅で詰めているときは、空きの見積もりを減らす
      else if (cols.length > per) cap = cols.length - 1; else per--;
      anchor = colKey(cols[0]);
      render(d, live);
      return;
    }
    const notes = root.querySelector('.ts-skipped');
    notes.textContent = d.skipped && d.skipped.length
      ? '表に出ない銘柄：' + d.skipped.map((x) => `${x.name}（${x.code}・${x.why}）`).join('、')
      : '';
  }

  // 表の枠の幅が変わったら測り直す(横画面で見る・窓の大きさを変えた・隠れていたタブが表に出たとき)
  (function watchWidth() {
    const wrap = root.querySelector('.ts-wrap');
    if (!wrap || !window.ResizeObserver) return;
    let lastW = wrap.clientWidth, t = null;
    new ResizeObserver(() => {
      clearTimeout(t);
      t = setTimeout(() => {
        const w = wrap.clientWidth;
        if (!last || !w || w === lastW) return;
        lastW = w; per = PER; cap = CAP;   // ページをめくるたびに測り直すと列が飛ぶので、測り直すのは幅が変わったときだけ
        page = 0; settle();
      }, 150);
    }).observe(wrap);
  })();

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

  // ---- 今の値に更新(本人の依頼 2026-12-28) ----
  // トークンが無ければ PC の受け口(kabulog_local_server.py)を窓で開いて取る。トークンがあれば attention_refresh.json をコミット → PCのタスクが現在値を attention_now.json に書く → それを API で待って表を描き直す。
  let nowOverride = null;
  const newer = (a, b) => (!a ? b : !b ? a : (b.date > a.date || (b.date === a.date && b.as_of > a.as_of)) ? b : a);
  (function () {
    const btn = el('button', 'ts-now', NARROW() ? '今の値' : '今の値に更新');   // スマホはボタンを1段に収めるため短く(2026-12-31)
    btn.type = 'button';
    btn.title = 'Yahoo!ファイナンスから日本株の現在値(ザラバ)を取り直す。平日9:00〜15:40・1〜2分かかる。このPCで押すとトークン無しで動く(受け口 127.0.0.1:8853)。スマホ等から押すにはGitHub連携のトークンが要り、PCのタスクが1分おきに受け取る';
    root.querySelector('.ts-head').append(btn);
    const status = (t) => { root.querySelector('.ts-status').textContent = t; };
    const REQ = 'docs/data_groups/attention_refresh.json', NOW = 'docs/data_groups/attention_now.json';
    const api = (p) => `https://api.github.com/repos/${REPO}/contents/${p}`;
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    async function readNow(h) {
      const r = await fetch(api(NOW) + '?ref=main&t=' + Date.now(), { headers: { ...h, Accept: 'application/vnd.github.raw+json' }, cache: 'no-store' });
      return r.ok ? r.json() : null;
    }
    // トークンが無い端末: この PC の受け口(127.0.0.1:8853、kabulog_local_server.py)を小さな窓で開く。
    // 受け口が取り終えると window.opener に結果を postMessage してくるので、それで描き直す(GitHub を待たない)。
    let pcTimer = null;
    function viaPc() {
      const w = window.open('http://127.0.0.1:8853/now', 'kabulognow', 'width=420,height=150');
      if (!w) { status('窓を開けませんでした(ポップアップが止められている)。'); return; }
      btn.disabled = true;
      const t0 = Date.now();
      clearInterval(pcTimer);
      pcTimer = setInterval(() => {
        const sec = Math.round((Date.now() - t0) / 1000);
        if (sec > 240) { clearInterval(pcTimer); btn.disabled = false;
          status('届きませんでした。このPC以外から押したか、PCの受け口(127.0.0.1:8853)が止まっています。スマホ等から使うにはGitHub連携(● → メモ画面)のトークンが要ります。'); return; }
        status(`現在値を取得中…（${sec}秒・このPCで取得）`);
      }, 1000);
    }
    window.addEventListener('message', (e) => {
      if (e.origin !== 'http://127.0.0.1:8853' || !e.data || e.data.type !== 'kabulog-now') return;
      clearInterval(pcTimer); btn.disabled = false;
      const n = e.data.data;
      if (!e.data.ok || !n || !n.p) { status('取得に失敗しました（PCの automation\\logs\\attention-now.log を参照）'); return; }
      nowOverride = n;
      load().then(() => status(`${n.as_of.slice(11)} の現在値に更新しました`));
    });
    btn.addEventListener('click', async () => {
      const jt = new Date(Date.now() + 9 * 3600e3), hm = jt.getUTCHours() * 100 + jt.getUTCMinutes(), wd = jt.getUTCDay();
      if (wd === 0 || wd === 6 || hm < 900 || hm > 1540) { status('現在値の取得は平日の9:00〜15:40だけ動きます（PCのタスクが受け取るため）。'); return; }
      if (!token()) return viaPc();
      const h = { Authorization: 'Bearer ' + token(), Accept: 'application/vnd.github+json' };
      btn.disabled = true;
      const t0 = Date.now();
      try {
        const before = await readNow(h).catch(() => null);
        const cur = await fetch(api(REQ) + '?ref=main&t=' + Date.now(), { headers: h, cache: 'no-store' });
        const sha = cur.ok ? (await cur.json()).sha : undefined;
        const body = JSON.stringify({ requested: new Date().toISOString() }) + '\n';
        const put = await fetch(api(REQ), { method: 'PUT', headers: h, body: JSON.stringify({
          message: 'Request attention now prices', content: btoa(body), branch: 'main', ...(sha ? { sha } : {}) }) });
        if (!put.ok) throw Error('依頼の保存に失敗(' + put.status + ')');
        for (;;) {
          const sec = Math.round((Date.now() - t0) / 1000);
          if (sec > 300) { status('5分待っても届きませんでした。GitHub Actions の混雑か、取得に失敗した可能性があります。'); break; }
          status(`現在値を取得中…（${sec}秒）`);
          await sleep(8000);
          const n = await readNow(h).catch(() => null);
          if (n && (!before || n.as_of !== before.as_of || n.date !== before.date)) {
            nowOverride = n;
            load().then(() => status(`${n.as_of.slice(11)} の現在値に更新しました`));
            break;
          }
        }
      } catch (e) {
        status('更新できませんでした: ' + e.message);
      }
      btn.disabled = false;
    });
  })();

  function load() { return Promise.all([
    get('./data_personal/bottom-up.json'),
    get('./data_groups/index.json').catch(() => null),
    get('./data_groups/attention_ts.json').catch(() => null),
    get('./data_groups/attention_live.json').catch(() => null),
    get('./data_ath/events.json').catch(() => null),
    get('./data_groups/us_morning.json').catch(() => null),
    get('./data_groups/attention_long.json').catch(() => null),
    nowOverride ? Promise.resolve(nowOverride) : get('./data_groups/attention_now.json').catch(() => null),
  ]).then(([list, idx, ts, live, ath, mo, lg, nw]) => {
    live = newer(live, nw && nw.p && Object.keys(nw.p).length ? nw : null);
    setAth(ath);
    longBase = (lg && lg.stocks) || {};
    listData = list;
    loadAlerts(list);
    listOrder = (list.timeseries_order || []).map((c) => String(c).toUpperCase());
    const codes = new Set((list.items || []).map((x) => String(x.code || '').toUpperCase()));
    const fresh = ts && (!idx || ts.updated >= idx.updated) &&
      ts.stocks.every((s) => codes.has(s.code)) &&
      [...codes].every((c) => ts.stocks.some((s) => s.code === c) || (ts.skipped || []).some((s) => s.code === c));
    // まとめ列の設定は bottom-up.json を直接見る(attention_ts.json の作り直しを待たずに反映するため)
    const show = (d) => {
      // サイトの並びが端末の並びに追いついたら、端末の並びは消す(以後はサイトの並びに従う)
      try {
        const local = JSON.parse(ls.get(ORDER_KEY) || 'null');
        if (local) { const saved = local; ls.del(ORDER_KEY); if (JSON.stringify(keyOrder(d)) !== JSON.stringify(saved)) ls.set(ORDER_KEY, JSON.stringify(saved)); }
      } catch (e) { /* 壊れていたら無視 */ }
      render(applyOrder(d), applyMorning(d, live, mo));
      if (!settled) { settled = true; settle(); }
    };
    if (fresh) return show({ ...ts, groups: list.timeseries_groups || ts.groups || [] });
    root.querySelector('.ts-status').textContent = '株価ファイルから計算中…';
    return Promise.all([get('./data_groups/prices.json'), get('./data_groups/us_prices.json').catch(() => null)])
      .then(([pr, us]) => show(fromPrices(list, pr, us)));
  }).catch(() => {
    root.querySelector('.ts-status').textContent = '取得できませんでした。再読み込みしてください。';
  }); }
  load();
})();
