/* 銘柄メモ — 株ログの全タブで銘柄名の右に ● を出し、押すとメモを読み書きできる。
 *
 * データの正本: docs/data_memo/memos.json (Claude は memo.py で追記して push する)
 * ブラウザからの保存:
 *   - GitHubトークンを設定済み → GitHub API で memos.json を直接コミット(全端末に反映)
 *   - 未設定 → この端末の localStorage にだけ保存(「未同期」と表示。後でトークンを入れると送信される)
 * ● 赤 = メモあり / 青 = メモなし
 * 同一オリジンの iframe(他リポジトリのタブも al00000000.github.io なので同一)にも親から差し込む。
 */
(function () {
  "use strict";

  // iframe の中で読み込まれたら、親の StockMemo を共有する(データとモーダルを1つにするため)
  try {
    if (window.parent !== window && window.parent.StockMemo) {
      window.StockMemo = window.parent.StockMemo;
      window.StockMemo.attach(document);
      return;
    }
  } catch (e) { /* 別オリジン: 単体で動く */ }

  const REPO = "AL00000000/kabulog";
  const PATH = "docs/data_memo/memos.json";
  const scriptSrc = (document.currentScript && document.currentScript.src) || location.href;
  const DATA_URL = new URL("data_memo/memos.json", scriptSrc).href;
  const LS_PENDING = "kabulog_memo_pending";
  const LS_TOKEN = "kabulog_gh_token";
  const CODE_RE = /^[0-9][0-9][0-9][0-9A-Z]$/;

  const LOCK_URL = new URL("data_lockup/lockup.json", scriptSrc).href;
  let lockups = {};
  const NT_URL = new URL("data_alert/nontaishaku.json", scriptSrc).href;
  let ntAlert = null;                     // 非貸借で年初来(1〜6月は前年6月末から)+200%以上(build_nontaishaku.py)。「！」を付ける                       // IPOのロックアップ(build_lockup.py)。期限の31日前〜期限日に「!」を付ける
  const GAP_URL = new URL("data_athgap/gap.json", scriptSrc).href;
  let gaps = {};                          // 上場来高値との差(build_ath_gap.py)。銘柄名を金色・銀色に光らせる
  const PAGES_URL = new URL("data_memo/pages.json", scriptSrc).href;
  let pages = {};
  const GROUPS_URL = new URL("data_memo/groups.json", scriptSrc).href;
  let groupPages = {};                    // 銘柄グループの共通メモ(data_memo/groups.json)。メンバー全員の pages に同じリンクを足す(本人の指示 2026-12-26)                         // 銘柄ごとの個別ページ(data_memo/pages.json)。メモ画面にリンクを出し、●を赤にする
  let repo = { lists: {}, stocks: {} };   // memos.json の中身
  let loaded = false;
  const listeners = [];

  const readPending = () => { try { return JSON.parse(localStorage.getItem(LS_PENDING)) || {}; } catch (e) { return {}; } };
  const writePending = o => { try { localStorage.setItem(LS_PENDING, JSON.stringify(o)); } catch (e) { /* 保存できない環境 */ } };
  const token = () => { try { return localStorage.getItem(LS_TOKEN) || ""; } catch (e) { return ""; } };

  function stocks() {
    const out = Object.assign({}, repo.stocks || {});
    const p = readPending();
    for (const [c, v] of Object.entries(p)) { if (v === null) delete out[c]; else out[c] = v; }
    return out;
  }
  function get(code) { return stocks()[code] || null; }
  function hasMemo(code) {
    if ((pages[code] || []).length || (groupPages[code] || []).length) return true;
    const s = get(code);
    return !!(s && ((s.notes && s.notes.length) || s.list || (s.reason && s.reason.trim()) || (s.doc && s.doc.trim())));
  }
  function isEmpty(s) { return !s || (!(s.notes && s.notes.length) && !s.list && !(s.reason && s.reason.trim()) && !(s.doc && s.doc.trim())); }
  // 日本株(4桁)は株探、それ以外(米国ティッカー)は米国株探
  const stockUrl = code => /^[0-9]{3}[0-9A-Z]$/.test(code)
    ? "https://kabutan.jp/stock/?code=" + encodeURIComponent(code)
    : "https://us.kabutan.jp/stocks/" + encodeURIComponent(code);
  // notes の md 本文(doc)を簡易表示する
  function mdToHtml(src) {
    const inline = t => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\[\[(.+?)\]\]/g, "$1")
      .replace(/https?:\/\/[^\s)）<]+/g, u => '<a href="' + u + '" target="_blank" rel="noopener">' + u + "</a>");
    const out = []; let list = null;
    const flush = () => { if (list) { out.push("</" + list + ">"); list = null; } };
    for (const raw of String(src || "").split(/\r?\n/)) {
      const ln = raw.replace(/\s+$/, "");
      let m;
      if ((m = ln.match(/^(#{1,6})\s+(.*)$/))) { flush(); out.push('<div class="md-h">' + inline(m[2]) + "</div>"); }
      else if ((m = ln.match(/^\s*[-*]\s+(.*)$/))) { if (list !== "ul") { flush(); out.push("<ul>"); list = "ul"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if ((m = ln.match(/^\s*\d+\.\s+(.*)$/))) { if (list !== "ol") { flush(); out.push("<ol>"); list = "ol"; } out.push("<li>" + inline(m[1]) + "</li>"); }
      else if (!ln.trim() || /^<!--.*-->$/.test(ln.trim())) { flush(); }
      else { flush(); out.push("<p>" + inline(ln) + "</p>"); }
    }
    flush();
    return out.join("");
  }

  /* ---------- 読み込み ---------- */
  const b64dec = b => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\n/g, "")), c => c.charCodeAt(0)));
  const b64enc = s => { const u = new TextEncoder().encode(s); let bin = ""; for (const x of u) bin += String.fromCharCode(x); return btoa(bin); };

  async function apiGet() {
    const r = await fetch("https://api.github.com/repos/" + REPO + "/contents/" + PATH + "?ref=main&t=" + Date.now(), {
      headers: { Authorization: "Bearer " + token(), Accept: "application/vnd.github+json" }, cache: "no-store" });
    if (r.status === 404) return { data: { lists: {}, stocks: {} }, sha: null };
    if (!r.ok) throw new Error("GitHub API " + r.status);
    const j = await r.json();
    return { data: JSON.parse(b64dec(j.content)), sha: j.sha };
  }

  async function load() {
    try {
      if (token()) { repo = (await apiGet()).data; }
      else {
        const r = await fetch(DATA_URL + "?t=" + Date.now(), { cache: "no-store" });
        if (r.ok) repo = await r.json();
      }
    } catch (e) {
      try { const r = await fetch(DATA_URL + "?t=" + Date.now(), { cache: "no-store" }); if (r.ok) repo = await r.json(); } catch (e2) { /* 表示だけ続ける */ }
    }
    // 正本に反映済みの未同期分は消す
    const p = readPending();
    let changed = false;
    for (const [c, v] of Object.entries(p)) {
      if (JSON.stringify(v) === JSON.stringify((repo.stocks || {})[c] || null)) { delete p[c]; changed = true; }
    }
    if (changed) writePending(p);
    loaded = true;
    emit();
    if (token() && Object.keys(readPending()).length) sync().catch(() => {});
  }

  /* ---------- 保存 ---------- */
  let syncing = null;
  async function sync() {
    if (!token()) return false;
    if (syncing) return syncing;
    syncing = (async () => {
      for (let attempt = 0; attempt < 3; attempt++) {
        const p = readPending();
        const codes = Object.keys(p);
        if (!codes.length) return true;
        const { data, sha } = await apiGet();
        data.stocks = data.stocks || {};
        for (const c of codes) { if (p[c] === null) delete data.stocks[c]; else data.stocks[c] = p[c]; }
        data.updated = new Date().toISOString();
        const body = { message: "Update stock memo " + codes.join(",") + " (browser)",
          content: b64enc(JSON.stringify(data, null, 2) + "\n"), branch: "main" };
        if (sha) body.sha = sha;
        const r = await fetch("https://api.github.com/repos/" + REPO + "/contents/" + PATH, {
          method: "PUT", headers: { Authorization: "Bearer " + token(), Accept: "application/vnd.github+json" },
          body: JSON.stringify(body) });
        if (r.status === 409 || r.status === 422) continue;   // 他の更新と衝突 → 取り直して再試行
        if (!r.ok) throw new Error("GitHub API " + r.status + " " + (await r.text()).slice(0, 120));
        repo = data;
        // 送信中に増えた分は残す
        const now = readPending();
        for (const c of codes) if (JSON.stringify(now[c]) === JSON.stringify(p[c])) delete now[c];
        writePending(now);
        emit();
        return true;
      }
      throw new Error("衝突が続いたため保存できませんでした");
    })();
    try { return await syncing; } finally { syncing = null; }
  }

  function put(code, entry) {
    const p = readPending();
    p[code] = isEmpty(entry) ? null : entry;
    if (p[code] === null && !(repo.stocks || {})[code]) delete p[code];
    writePending(p);
    emit();
    return sync();
  }

  function emit() {
    for (const d of docs) refreshDots(d);
    for (const f of listeners) { try { f(); } catch (e) { console.error(e); } }
  }

  /* ---------- ● の差し込み ---------- */
  const docs = new Set();
  const CSS = `
.smemo-dot{display:inline-block;width:9px;height:9px;border-radius:50%;border:0;padding:0;margin:0 0 0 4px;
  vertical-align:middle;cursor:pointer;background:#5b8def;opacity:.55;flex:none;position:relative;top:-1px}
.smemo-dot:hover{opacity:1;transform:scale(1.25)}
.smemo-dot.has{background:#e5484d;opacity:1}
td.smemo-host{overflow:visible!important}
a.smemo-klink{color:inherit;text-decoration:none;border-bottom:1px dotted currentColor}
a.smemo-klink:hover{opacity:.75}
.smemo-lock{display:inline-block;min-width:14px;height:14px;line-height:14px;border-radius:7px;margin:0 0 0 3px;padding:0 3px;
  font:700 11px/14px system-ui,sans-serif;text-align:center;color:#1a1000;background:#ffb020;vertical-align:middle;cursor:pointer;flex:none;position:relative;top:-1px}
.smemo-lock.now{background:#ff5a36;color:#fff}
a.smemo-sk{display:inline-block;margin:0 0 0 3px;padding:0 3px;border-radius:3px;font:700 10px/13px system-ui,sans-serif;color:#fff!important;
  background:#2f7d5b;text-decoration:none!important;vertical-align:middle;position:relative;top:-1px;white-space:nowrap;flex:none}
a.smemo-sk:hover{background:#3a9b70}
.smemo-gold,.smemo-silver{background-image:linear-gradient(var(--smg),var(--smg))!important}
.smemo-gold{--smg:rgba(255,196,0,.2);box-shadow:inset 0 0 0 1px rgba(255,211,77,.85);animation:smemoGold 2.4s ease-in-out infinite}
.smemo-silver{--smg:rgba(170,190,220,.17);box-shadow:inset 0 0 0 1px rgba(176,194,220,.6);animation:smemoSilver 3.2s ease-in-out infinite}
.smemo-gold:not(td):not(th):not(li),.smemo-silver:not(td):not(th):not(li){border-radius:4px;padding:0 4px}
@keyframes smemoGold{50%{box-shadow:inset 0 0 0 1px #ffd34d,inset 0 0 11px rgba(255,205,50,.75)}}
@keyframes smemoSilver{50%{box-shadow:inset 0 0 0 1px #c3d0e2,inset 0 0 10px rgba(200,215,238,.6)}}
@media(prefers-reduced-motion:reduce){.smemo-gold,.smemo-silver{animation:none}}
`;
  const nameLike = t => {
    t = (t || "").trim();
    if (!t || t.length > 40 || CODE_RE.test(t)) return false;
    if (/^[\d\s,.\-+%:\/()年月日円株億万倍]+$/.test(t)) return false;
    if (/\d[\d,]*\.\d/.test(t) || /^\d{4}[-\/]\d/.test(t)) return false;   // 小数・日付を含むセル(例 "11.4欠7週")は名前ではない
    return /[A-Za-zＡ-Ｚａ-ｚ぀-ヿ一-鿿]/.test(t);
  };
  const ownText = el => (el ? el.textContent : "").replace(/\s+/g, " ").trim();
  // セルの先頭の文字列だけ(下に日付などの補足が付くセルで名前を取り出す)
  const firstText = el => {
    const w = el.ownerDocument.createTreeWalker(el, 4);
    for (let n = w.nextNode(); n; n = w.nextNode()) { const t = n.nodeValue.trim(); if (t) return t; }
    return ownText(el);
  };

  function makeDot(doc, code, name) {
    const b = doc.createElement("button");
    b.type = "button";
    b.className = "smemo-dot" + (hasMemo(code) ? " has" : "");
    b.dataset.smemo = code;
    b.dataset.smemoName = name || "";
    b.title = (hasMemo(code) ? "メモあり" : "メモを書く") + "(" + code + ")";
    return b;
  }

  // 株探へのリンク。行(またはカード)の中にその銘柄の株探リンクが無ければ、名前を株探リンクにする
  const KLINK = code => "https://kabutan.jp/stock/chart?code=" + encodeURIComponent(code);
  function ensureLink(doc, el, code, target, textNode) {
    const row = el.closest("tr, li, h3, h4, p, .top, .hd, .card") || target || el.parentElement;
    if (!row) return;
    for (const a of row.querySelectorAll('a[href*="kabutan.jp/stock"]')) if (a.href.indexOf(code) >= 0) return;
    const mk = () => { const a = doc.createElement("a"); a.href = KLINK(code); a.target = "_blank"; a.rel = "noopener"; a.className = "smemo-klink"; a.title = "株探で開く(" + code + ")"; return a; };
    if (textNode) {                                  // <li>4位 銘柄名 <span>コード</span> のような裸の文字
      const t = textNode.nodeValue, m = t.match(/^(\s*(?:\d+位)?\s*)(.*?)(\s*)$/);
      if (!m || !m[2]) return;
      const a = mk(); a.textContent = m[2];
      const frag = doc.createDocumentFragment();
      if (m[1]) frag.appendChild(doc.createTextNode(m[1]));
      frag.appendChild(a);
      if (m[3]) frag.appendChild(doc.createTextNode(m[3]));
      textNode.replaceWith(frag);
      return;
    }
    if (!target || target.closest("a") || target.querySelector("a")) {
      // 名前が別サイト(EDINET等)へのリンクなら壊さず、コードの方を株探リンクにする
      if (!el.closest("a") && !el.querySelector("a")) {
        const a = mk();
        if (/^(TD|TH|LI)$/.test(el.tagName)) { while (el.firstChild) a.appendChild(el.firstChild); el.appendChild(a); }
        else { el.replaceWith(a); a.appendChild(el); }
      }
      return;
    }
    if (/^(TD|TH|LI)$/.test(target.tagName)) {
      const w = doc.createTreeWalker(target, 4);
      for (let n = w.nextNode(); n; n = w.nextNode()) {
        if (n.nodeValue.trim()) { const a = mk(); n.replaceWith(a); a.appendChild(n); return; }
      }
      return;
    }
    const a = mk();
    while (target.firstChild) a.appendChild(target.firstChild);
    target.appendChild(a);
  }

  function decorate(doc) {
    const leaves = doc.querySelectorAll("td, th, span, a, b, strong, div, li");
    for (const el of leaves) {
      if (el.childElementCount) continue;
      const code = el.textContent.trim();
      if (code.length !== 4 || !CODE_RE.test(code)) continue;
      if (el.closest("thead, .smemo-skip, select, option, button, #smemo-modal")) continue;
      const cell = el.closest("td, th, li") || el;
      let target = null, mode = "append", name = "";
      const pt = el.previousSibling;
      if (pt && pt.nodeType === 3 && nameLike(pt.nodeValue.replace(/^\s*\d+位/, "")) && /^(LI|TD)$/.test(cell.tagName) && pt.parentNode === cell) {
        // <li>4位 ＶＡＬＵＥＮＥＸ <span>4422</span> …</li>
        name = pt.nodeValue.replace(/^\s*\d+位/, "").trim();
        if (!el.nextElementSibling || !el.nextElementSibling.classList.contains("smemo-dot")) {
          ensureLink(doc, el, code, null, pt);
          el.after(makeDot(doc, code, name));
        }
        continue;
      }
      if (ownText(cell) !== code && cell !== el) {
        // 名前とコードが同じセル(例: <a>キオクシア</a><br><span>285A</span>)
        const cand = [...cell.children].find(c => c !== el && !c.contains(el) && nameLike(ownText(c)));
        if (!cand) continue;
        target = cand; mode = "after"; name = ownText(cand);
      } else {
        const nx = cell.nextElementSibling, pv = cell.previousElementSibling;
        const pick = nameLike(ownText(nx)) ? nx : ((nameLike(ownText(pv)) || (pv && nameLike(firstText(pv)))) && pv && (pv.tagName === cell.tagName || pv.tagName === "A") ? pv : null);
        if (!pick) continue;
        target = pick; name = firstText(pick);
        mode = /^(TD|TH|LI)$/.test(pick.tagName) ? "append" : "after";
      }
      const holder = mode === "append" ? target : target.parentElement;
      if (!holder) continue;
      ensureLink(doc, el, code, target);
      const existing = mode === "append" ? target.querySelector(":scope > .smemo-dot")
        : (target.nextElementSibling && target.nextElementSibling.classList.contains("smemo-dot") ? target.nextElementSibling : null);
      if (existing) { if (existing.dataset.smemo !== code) existing.dataset.smemo = code; continue; }
      const dot = makeDot(doc, code, name);
      if (mode === "append") { target.appendChild(dot); if (target.tagName === "TD") target.classList.add("smemo-host"); }
      else target.after(dot);
    }
  }

  // ファンドが売れるようになる頃の銘柄の ● の右に「!」(本人の指示 2026-12-07)。押すと理由を出す
  //  1. ファンドのロックアップ期限の31日前〜期限の7日後(期限まで7日以内・期限後は赤)
  //  2. ファンドの「公開価格の◯倍で解除」の条件価格に、終値が90%以上まで近づいたとき(未達)／届いた日から14日間(赤)
  const LOCK_AHEAD = 31, LOCK_AFTER = 7, NEAR = 0.9, MET_DAYS = 14;
  function lockInfo(code) {
    const v = lockups[code];
    if (!v) return null;
    const t0 = new Date(today() + "T00:00:00");
    const days = e => Math.round((new Date(e + "T00:00:00") - t0) / 864e5);
    const yen = x => Math.round(x).toLocaleString() + "円";
    const funds = v.terms.filter(t => t.fund);
    const reasons = [];
    let urgent = false;
    // 期限で売れるようになる
    const byEnd = {};
    for (const t of funds) if (t.end) { const d = days(t.end); if (d >= -LOCK_AFTER && d <= LOCK_AHEAD) (byEnd[t.end] = byEnd[t.end] || []).push(t); }
    for (const [end, ts] of Object.entries(byEnd)) {
      const d = days(end);
      if (d <= 7) urgent = true;
      reasons.push(`【期限】${ts.map(t => t.holder + "（" + t.pct + "・" + t.text + "）").join("、")}のロックアップが ${end} ごろに切れる` +
        (d > 0 ? `（あと${d}日）。期限の翌日から売れる。` : d === 0 ? "（今日）。明日から売れる。" : `（${-d}日前に切れた）。今は売れる状態。`) +
        ts.filter(t => t.met).map(t => `※${t.holder}は ${t.met} に株価条件（${yen(t.release_price)}）に届き、その時点で売れる状態になっている。`).join(""));
    }
    // 株価の条件で売れるようになる
    const px = v.px;
    for (const t of funds) {
      if (!t.release_price || !px) continue;
      if (t.end && days(t.end) < 0) continue;                 // 期限が過ぎたら条件は関係ない
      if (t.met) {
        const d = -days(t.met);
        if (d <= MET_DAYS) { urgent = true; reasons.push(`【株価条件・到達】${t.holder}（${t.pct}）は公開価格の${t.release}倍（${yen(t.release_price)}）以上で売れる条件。${t.met} の終値で届いたので、その時点から売れる状態（${d}日前）。`); }
      } else if (px.close >= t.release_price * NEAR) {
        reasons.push(`【株価条件・接近】${t.holder}（${t.pct}）は公開価格の${t.release}倍（${yen(t.release_price)}）以上で売れる条件。終値 ${yen(px.close)}（${px.date}）で、あと${((t.release_price / px.close - 1) * 100).toFixed(1)}%。`);
      }
    }
    if (!reasons.length) return null;
    const lines = [`${v.name}（${code}・${v.listed}上場${v.offer ? "・公開価格" + yen(v.offer) : ""}）：ファンドが売れるようになる頃`, ...reasons, "",
      "期限は上場日＋期間の目安（正式な日は目論見書）。株価条件は終値で判定（実際の条件は終値か場中かなど銘柄による）。ファンドかどうかは株主名で判定。出典 ipokiso.com"];
    return { urgent, title: lines.join("\n") };
  }
  // 非貸借の急騰(本人の指示 2026-12-26)。ロックアップの「！」と同じ場所に出し、理由はつなげて出す
  function ntInfo(code) {
    const v = ntAlert && ntAlert.stocks && ntAlert.stocks[code];
    if (!v) return null;
    return { urgent: true, title: `${v.n}（${code}）：非貸借銘柄が${ntAlert.kind} +${v.r}%（${ntAlert.base} 終値 ${v.base.toLocaleString()}円 → ${ntAlert.asof} ${v.last.toLocaleString()}円）。` +
      `信用区分は「${v.kubun}」で、制度信用での空売りができない。初めて「！」が付いた日 ${v.first}。\n` +
      `判定：期間騰落率タブの銘柄で、1〜6月は前年6月末の終値から、7〜12月は前年の大納会の終値から +200%以上。貸借かどうかはJPXの一覧（${ntAlert.list_asof}）。` };
  }
  function mergeInfo(a, b) {
    if (!a) return b; if (!b) return a;
    return { urgent: a.urgent || b.urgent, title: b.title + "\n\n" + a.title };
  }
  // ● のすぐ後ろに並ぶ「!」「紹介」のうち、指定のクラスのものを探す(並び順に左右されない)
  const sib = (b, cls) => { for (let n = b.nextElementSibling; n && (n.classList.contains("smemo-lock") || n.classList.contains("smemo-sk")); n = n.nextElementSibling) if (n.classList.contains(cls)) return n; return null; };
  function markLocks(doc) {
    for (const b of doc.querySelectorAll(".smemo-dot")) {
      const info = mergeInfo(lockInfo(b.dataset.smemo), ntInfo(b.dataset.smemo));
      let x = sib(b, "smemo-lock");
      if (!info) { if (x) x.remove(); continue; }
      if (!x) { x = doc.createElement("span"); x.className = "smemo-lock"; x.textContent = "!"; b.after(x); }
      x.classList.toggle("now", info.urgent);
      x.title = info.title;
      x.setAttribute("aria-label", "注意（押すと理由）");
    }
  }

  // 銘柄名を光らせる(本人の依頼 2026-12-16)。金=上場来高値の更新から5営業日以内、銀=終値が上場来高値の-10%以内。
  // ● が付いた場所の銘柄名(セルの中なら そのセル、そうでなければ直前の要素)に付ける。
  // 注目銘柄タブの見出し(.ts-name)は金色を自前で出しているので、ここでは銀だけを付ける
  function markGaps(doc) {
    const want = new Map();
    for (const b of doc.querySelectorAll(".smemo-dot")) {
      const g = gaps[b.dataset.smemo];
      if (!g) continue;
      const th = b.closest(".ts-name");
      if (th) {
        if (g[0] === 2 && !th.matches(".ath-name,.ath-recent")) want.set(th, g);
        continue;
      }
      const p = b.parentElement;
      const cell = p && /^(TD|TH)$/.test(p.tagName);
      const prev = b.previousElementSibling;
      const el = cell ? p : prev && !prev.classList.contains("smemo-dot") ? prev : p;
      if (el) want.set(el, g);
    }
    // ● が付かない書き方の表も拾う: 「7600 銘柄名」の株探リンク／「3633<span>銘柄名</span>」のセル／「銘柄名 <span>4588・グロース</span>」／「銘柄名 <span>(3248)</span>」
    const add = (el, code) => {
      const g = gaps[code];
      if (!g || want.has(el) || el.closest(".ts-name, .smemo-skip, #smemo-modal, thead")) return;
      const box = el.closest("td, th, li") || el;
      const cell = /^T[DH]$/.test(box.tagName) && box.textContent.trim().length < 60 ? box : el;
      if (want.has(cell) || (el.closest("tr, li") || box).querySelector('.smemo-dot[data-smemo="' + code + '"]')) return;
      want.set(cell, g);
    };
    for (const a of doc.querySelectorAll('a[href*="kabutan.jp/stock"]')) {
      const m = a.href.match(/code=([0-9][0-9A-Z]{3})(?![0-9A-Z])/);
      if (m && a.textContent.trim()) add(a, m[1]);
    }
    for (const el of doc.querySelectorAll("td > span, td > small, td > div")) {
      const td = el.parentElement, t = td.firstChild;
      if (t && t.nodeType === 3 && CODE_RE.test(t.nodeValue.trim()) && nameLike(el.textContent)) { add(td, t.nodeValue.trim()); continue; }
      const m = !el.childElementCount && el.textContent.trim().match(/^(?:([0-9][0-9]{2}[0-9A-Z])・|[（(]([0-9][0-9]{2}[0-9A-Z])[）)]$)/);
      if (m && el.previousSibling && nameLike(el.previousSibling.textContent)) add(td, m[1] || m[2]);
    }
    for (const el of doc.querySelectorAll(".smemo-gold,.smemo-silver")) if (!want.has(el)) {
      el.classList.remove("smemo-gold", "smemo-silver");
      if (el.dataset.smemoGap) { if (el.title === el.dataset.smemoGap) el.removeAttribute("title"); delete el.dataset.smemoGap; }
    }
    for (const [el, g] of want) {
      el.classList.toggle("smemo-gold", g[0] === 1);
      el.classList.toggle("smemo-silver", g[0] === 2);
      const t = (g[0] === 1 ? "上場来高値を更新（" + (g[6] ? g[6] + "営業日前" : "直近の営業日") + "）" : "上場来高値まで−10%以内") +
        "：終値は上場来高値 " + g[2].toLocaleString() + "円（" + g[3] + "）の " + (g[1] > 0 ? "+" : "") + g[1] + "%。" + g[4] + " 時点";
      if (!el.title || el.title === el.dataset.smemoGap) { el.title = t; el.dataset.smemoGap = t; }
    }
  }

  // 個別銘柄紹介(docs/shoukai.html)がある銘柄だけ、● の右に小さな「紹介」リンク(本人の指示を別のClaudeが具体化・2026-12-28)
  const BASE_URL = PAGES_URL.replace(/data_memo\/pages\.json$/, "");
  function markShoukai(doc) {
    for (const b of doc.querySelectorAll(".smemo-dot")) {
      const pg = (pages[b.dataset.smemo] || []).find(x => x.kind === "shoukai");
      let x = sib(b, "smemo-sk");
      if (!pg) { if (x) x.remove(); continue; }
      if (x) continue;
      x = doc.createElement("a"); x.className = "smemo-sk"; x.textContent = "紹介";
      x.href = new URL(pg.url, BASE_URL).href; x.target = "_blank"; x.rel = "noopener";
      x.title = "個別銘柄紹介：事業別の売上・利益（" + b.dataset.smemo + "）";
      b.after(x);
    }
  }

  function refreshDots(doc) {
    for (const b of doc.querySelectorAll(".smemo-dot")) {
      const h = hasMemo(b.dataset.smemo);
      b.classList.toggle("has", h);
      b.title = (h ? "メモあり" : "メモを書く") + "(" + b.dataset.smemo + ")";
    }
    markShoukai(doc);
    markLocks(doc);
    markGaps(doc);
  }

  function attach(doc) {
    if (!doc || docs.has(doc) || !doc.body) return;
    docs.add(doc);
    const st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);
    doc.addEventListener("click", ev => {
      const lk = ev.target.closest && ev.target.closest(".smemo-lock");
      if (lk) { ev.preventDefault(); ev.stopPropagation(); (doc.defaultView || window).alert(lk.title); return; }   // スマホは title が見えないので押したら出す
      const b = ev.target.closest && ev.target.closest(".smemo-dot");
      if (!b) return;
      ev.preventDefault(); ev.stopPropagation();
      open(b.dataset.smemo, b.dataset.smemoName);
    }, true);
    let timer = null;
    const run = () => { timer = null; try { decorate(doc); markShoukai(doc); markLocks(doc); markGaps(doc); } catch (e) { console.error(e); } };
    new MutationObserver(muts => {
      if (muts.every(m => [...m.addedNodes].every(n => n.classList && (n.classList.contains("smemo-dot") || n.classList.contains("smemo-lock") || n.classList.contains("smemo-sk"))))) return;
      if (!timer) timer = setTimeout(run, 250);
    }).observe(doc.body, { childList: true, subtree: true, characterData: true });
    run();
    // 中の iframe にも差し込む
    const hook = f => {
      const go = () => { try { if (f.contentDocument && f.contentDocument.readyState !== "loading") attach(f.contentDocument); } catch (e) { /* 別オリジン */ } };
      if (f.dataset.smemoHooked) { go(); return; }
      f.dataset.smemoHooked = "1";
      f.addEventListener("load", () => { try { docs.delete(f.contentDocument); } catch (e) {} go(); });
      go();
    };
    doc.querySelectorAll("iframe").forEach(hook);
    new MutationObserver(() => doc.querySelectorAll("iframe:not([data-smemo-hooked])").forEach(hook))
      .observe(doc.body, { childList: true, subtree: true });
  }

  /* ---------- モーダル ---------- */
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const linkify = s => esc(s).replace(/https?:\/\/[^\s)）]+/g, u => '<a href="' + u + '" target="_blank" rel="noopener">' + u + "</a>");
  const today = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
  const LIST_LABEL = { "": "なし", avoid: "不誠実・買う理由なし", buy: "不誠実だが、それをしのぐ買う理由あり" };

  let modal = null, cur = null;
  function ensureModal() {
    if (modal) return modal;
    const st = document.createElement("style");
    st.textContent = `
#smemo-modal{position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.45);display:flex;align-items:flex-start;justify-content:center;padding:6vh 12px;overflow:auto}
#smemo-modal[hidden]{display:none}
#smemo-modal a{color:#68d8d5}
#smemo-modal textarea,#smemo-modal input,#smemo-modal button{background:#152235;color:#e2ebf5;border:1px solid #3c5068;border-radius:6px}
#smemo-modal .box{background:#111d2c;color:#e2ebf5;border:1px solid #2c3c50;width:min(640px,100%);border-radius:10px;padding:16px 18px;box-shadow:0 10px 40px rgba(0,0,0,.3);font-size:14px;line-height:1.6}
#smemo-modal h3{margin:0 0 6px;font-size:17px}
#smemo-modal .sub{color:#888;font-size:12px}
#smemo-modal .pages{margin:8px 0;padding:6px 10px;border:1px solid #2c3c50;border-radius:8px;font-size:14px;line-height:1.7}
#smemo-modal .pages a{color:#ffca89;font-weight:bold}
#smemo-modal .lists{display:flex;flex-wrap:wrap;gap:6px 14px;margin:10px 0}
#smemo-modal .note{border-left:3px solid #e5484d;padding:4px 8px;margin:8px 0;background:rgba(127,127,127,.07);border-radius:0 6px 6px 0;white-space:pre-wrap;word-break:break-all}
#smemo-modal .note .meta{color:#888;font-size:12px;display:flex;gap:8px;align-items:center}
#smemo-modal .note .meta button{font-size:11px;padding:0 6px;cursor:pointer}
#smemo-modal textarea{width:100%;box-sizing:border-box;min-height:70px;font:inherit;padding:6px}
#smemo-modal .row{display:flex;gap:8px;align-items:center;margin-top:8px;flex-wrap:wrap}
#smemo-modal .row button{padding:4px 14px;cursor:pointer}
#smemo-modal .status{font-size:12px;color:#888}
#smemo-modal .status.warn{color:#c47a00}
#smemo-modal .status.err{color:#e5484d}
#smemo-modal details{margin-top:12px;font-size:12px;color:#888}
#smemo-modal details input{width:100%;box-sizing:border-box;font:inherit;padding:4px}
#smemo-modal .doc{border:1px solid #2c3c50;border-radius:8px;padding:6px 10px;margin:8px 0;background:rgba(104,216,213,.05);max-height:45vh;overflow:auto}
#smemo-modal .doc summary{cursor:pointer;color:#68d8d5;font-size:13px}
#smemo-modal .doc p{margin:4px 0}#smemo-modal .doc ul,#smemo-modal .doc ol{margin:4px 0;padding-left:22px}
#smemo-modal .doc .md-h{font-weight:bold;color:#ffca89;margin:10px 0 2px}
#smemo-modal .x{float:right;border:0!important;background:none!important;font-size:20px;cursor:pointer;color:#888}
`;
    document.head.appendChild(st);
    modal = document.createElement("div");
    modal.id = "smemo-modal"; modal.hidden = true;
    modal.innerHTML = '<div class="box"></div>';
    modal.addEventListener("click", e => { if (e.target === modal) close(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape" && !modal.hidden) close(); });
    document.body.appendChild(modal);
    return modal;
  }
  function close() { if (modal) modal.hidden = true; cur = null; }

  function open(code, name) {
    ensureModal();
    cur = { code, name: name || (get(code) || {}).name || "" };
    render();
    modal.hidden = false;
    const ta = modal.querySelector("textarea.new"); if (ta) ta.focus();
  }

  function statusHTML(msg, cls) {
    const pend = readPending();
    if (msg) return '<span class="status ' + (cls || "") + '">' + esc(msg) + "</span>";
    if (!token()) return '<span class="status warn">この端末にだけ保存されます(GitHub連携が未設定)。</span>';
    if (pend[cur.code] !== undefined) return '<span class="status warn">未同期(送信待ち)</span>';
    return '<span class="status">GitHubに保存済み</span>';
  }

  function render(msg, cls) {
    if (!cur) return;
    const s = get(cur.code) || { name: cur.name, notes: [] };
    const name = s.name || cur.name;
    const notes = s.notes || [];
    const box = modal.querySelector(".box");
    box.innerHTML =
      '<button class="x" title="閉じる">×</button>' +
      "<h3>" + esc(name) + ' <span class="sub">' + esc(cur.code) + "</span></h3>" +
      '<div class="sub"><a href="' + stockUrl(cur.code) + '" target="_blank" rel="noopener">株探で開く ↗</a>　<a href="' + esc(new URL("shoukai.html?code=" + encodeURIComponent(cur.code), PAGES_URL.replace(/data_memo\/pages\.json$/, "")).href) + '" target="_blank" rel="noopener">騰落率と会社の紹介 ↗</a></div>' +
      ((pages[cur.code] || []).concat(groupPages[cur.code] || []).length ? '<div class="pages">' + (pages[cur.code] || []).concat(groupPages[cur.code] || []).map(pg =>
        '<a href="' + esc(new URL(pg.url, PAGES_URL.replace(/data_memo\/pages\.json$/, "")).href) + '" target="_blank" rel="noopener">📄 ' + esc(pg.title) + ' ↗</a>' +
        (pg.date ? ' <span class="sub">' + esc(pg.date) + "</span>" : "")).join("<br>") + "</div>" : "") +
      '<div class="lists">' + ["", "avoid", "buy"].map(k =>
        '<label><input type="radio" name="smemo-list" value="' + k + '"' + ((s.list || "") === k ? " checked" : "") + "> " + LIST_LABEL[k] + "</label>").join("") + "</div>" +
      '<div class="reasonbox"' + (s.list === "buy" ? "" : " hidden") + '><div class="sub">買う理由</div><textarea class="reason" placeholder="不誠実さをしのぐ買う理由">' + esc(s.reason || "") + "</textarea></div>" +
      (s.doc ? '<details class="doc" open><summary>notes のメモ(' + esc(s.doc_path || "") + ')— 編集は notes 側で。下の欄に書いたメモは notes にも入ります</summary>' + mdToHtml(s.doc) + "</details>" : "") +
      (notes.length ? notes.map((n, i) =>
        '<div class="note"><div class="meta">' + esc(n.date || "") + " " + esc(n.by || "") +
        ' <button data-del="' + i + '">削除</button></div>' + linkify(n.text) +
        (n.src && n.src.length ? '<div class="sub">出典: ' + n.src.map(u => '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + esc(u.replace(/^https?:\/\/(www\.)?/, "").slice(0, 40)) + "</a>").join(" / ") + "</div>" : "") +
        "</div>").join("") : '<div class="sub" style="margin:8px 0">メモはまだありません。</div>') +
      '<textarea class="new" placeholder="メモを追加(Ctrl+Enterで保存)"></textarea>' +
      '<div class="row"><button class="save">保存</button>' + statusHTML(msg, cls) + "</div>" +
      '<details><summary>GitHub連携(全端末・Claudeと共有する場合)</summary>' +
      "<p>トークンを入れると、メモは株ログのリポジトリ(公開)の data_memo/memos.json に直接保存され、他の端末やClaudeからも見えます。" +
      "fine-grained token で、対象リポジトリを kabulog だけ・権限を Contents: Read and write だけにしたものを推奨。トークンはこのブラウザの中にだけ保存されます。</p>" +
      '<input type="password" class="tok" placeholder="github_pat_..." value="' + (token() ? "********" : "") + '">' +
      '<div class="row"><button class="tsave">トークンを保存</button><button class="tclear">削除</button></div></details>';

    box.querySelector(".x").onclick = close;
    const reasonBox = box.querySelector(".reasonbox");
    box.querySelectorAll('input[name="smemo-list"]').forEach(r => r.onchange = () => { reasonBox.hidden = r.value !== "buy" || !r.checked; });
    box.querySelectorAll("[data-del]").forEach(b => b.onclick = () => {
      if (!confirm("このメモを削除しますか?")) return;
      const e = clone(s, name); e.notes.splice(+b.dataset.del, 1); save(e);
    });
    const doSave = () => {
      const e = clone(s, name);
      const sel = box.querySelector('input[name="smemo-list"]:checked');
      e.list = sel && sel.value ? sel.value : undefined;
      if (!e.list) delete e.list;
      const rs = box.querySelector("textarea.reason").value.trim();
      if (rs) e.reason = rs; else delete e.reason;
      const t = box.querySelector("textarea.new").value.trim();
      if (t) e.notes.push({ date: today(), by: "本人", text: t });
      save(e);
    };
    box.querySelector(".save").onclick = doSave;
    box.querySelector("textarea.new").onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) doSave(); };
    box.querySelector(".tsave").onclick = () => {
      const v = box.querySelector(".tok").value.trim();
      if (!v || v === "********") return;
      try { localStorage.setItem(LS_TOKEN, v); } catch (e) {}
      render("確認中…");
      load().then(() => sync()).then(() => render("トークンを保存しました。")).catch(err => render("トークンで読み書きできません: " + err.message, "err"));
    };
    box.querySelector(".tclear").onclick = () => { try { localStorage.removeItem(LS_TOKEN); } catch (e) {} render("トークンを削除しました。"); };
  }

  function clone(s, name) {
    const e = JSON.parse(JSON.stringify(s || {}));
    e.name = e.name || name || cur.name;
    e.notes = e.notes || [];
    return e;
  }
  function save(entry) {
    const code = cur.code;
    const p = put(code, entry);
    render(token() ? "保存中…" : null);
    Promise.resolve(p).then(() => { if (cur && cur.code === code) render(); })
      .catch(err => { if (cur && cur.code === code) render("GitHubへの保存に失敗(この端末には保存済み): " + err.message, "err"); });
  }

  window.StockMemo = {
    attach, open, get, stockUrl, mdToHtml, stocks, hasMemo, put, sync, reload: load,
    lists: () => repo.lists || {},
    isLoaded: () => loaded,
    onChange: f => { listeners.push(f); if (loaded) f(); },
    pendingCount: () => Object.keys(readPending()).length,
    hasToken: () => !!token(),
  };
  const loadLocks = () => fetch(LOCK_URL + "?t=" + Math.floor(Date.now() / 36e5), { cache: "no-cache" })
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.stocks) { lockups = j.stocks; for (const d of docs) markLocks(d); } }).catch(() => {});
  const loadGaps = () => fetch(GAP_URL + "?t=" + Math.floor(Date.now() / 6e5), { cache: "no-cache" })
    .then(r => r.ok ? r.json() : null).then(j => {
      if (!j || !j.s) return;
      gaps = j.s;
      for (const d of docs) markGaps(d);
      const a = document.getElementById("athAsof");
      if (a) a.textContent = "（" + j.updated + " の終値時点・金" + j.gold + "／銀" + j.silver + "銘柄）";
    }).catch(() => {});
  const loadPages = () => fetch(PAGES_URL + "?t=" + Math.floor(Date.now() / 6e5), { cache: "no-cache" })
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.stocks) { pages = j.stocks; for (const d of docs) refreshDots(d); } }).catch(() => {});
  const loadNt = () => fetch(NT_URL + "?t=" + Math.floor(Date.now() / 6e5), { cache: "no-cache" })
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.stocks) { ntAlert = j; for (const d of docs) markLocks(d); } }).catch(() => {});
  const loadGroups = () => fetch(GROUPS_URL + "?t=" + Math.floor(Date.now() / 6e5), { cache: "no-cache" })
    .then(r => r.ok ? r.json() : null).then(j => {
      if (!j || !j.groups) return;
      const m = {};
      for (const [id, g] of Object.entries(j.groups)) for (const c of g.codes || [])
        (m[c] = m[c] || []).push({ title: g.title, url: "memo_group.html?g=" + encodeURIComponent(id), date: ((g.notes || []).slice(-1)[0] || {}).date || "" });
      groupPages = m; for (const d of docs) refreshDots(d);
    }).catch(() => {});
  const start = () => { attach(document); load(); loadLocks(); loadGaps(); loadPages(); loadNt(); loadGroups(); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
