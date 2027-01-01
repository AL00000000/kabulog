/* 株ログ：タブの検索(文字・音声)。本人の依頼 2026-12-21
   - 上の「検索」ボタン(または / キー)で一覧の一番上に検索欄を出し、打つそばから絞り込む
   - 音声はブラウザの音声認識(Web Speech API)。聞き違い(例「新進高値」)は、似ている順で拾う
   - WORDS は読みがなと言い換え。タブを足したらここにも足すと見つけやすい(無くてもタブ名と説明文では引ける) */
(function () {
  'use strict';
  const WORDS = {
    zettai: 'にゅーすかんし ニュース監視 ぜったいかくにん 絶対確認 通知 お知らせ 見張り キーワード 富士フイルム レゾナック', bottomup: 'ちゅうもくめいがら ウォッチリスト 監視銘柄', period: 'きかんとうらくりつ 年初来 値上がり率 期間登録率', theme: 'てーましすう 独自指数 フィジカルAI SPE メモリー DRAM NAND HDD セキュリティ 飲食 減税 ウエハー 宇宙 防衛 IPO 自動運転 エンタメ 建設 銀行 電線 半導体材料 電子部品 リユース', mirustock: 'かぶかしすう みるべきかぶしきしすう 見るべき株式指数 日経平均 TOPIX ナスダック S&P500 SP500 SOX KOSPI コスピ ダウ VIX 金利 指数 マイナー指数 インド SENSEX ドイツ DAX 欧州 ハンセン 上海 台湾 ブラジル 新高値 取引来高値',
    miru: 'そのたしすう みるべきそのたしすう 見るべきその他指数 CDS 金 ゴールド 原油 ビットコイン 実質金利 指数', ranking: 'ばいばいだいきんらんきんぐ', baibai: 'ばいばいだいきん 出来高', turnover: 'しじょうかっきょうど 東証売買代金',
    streaks: 'しすうれんとうにっすう 連騰 連落', sector: 'ぎょうしゅべつとうらく セクター', fx: 'かわせ しょうひん ドル円 コモディティ', min5: 'とぴっくすいれかえ', ret500: 'ひごとのとうらくりつらんきんぐ 500億 前日比',
    yori: 'よりつきからのねあがりりつ 寄り付き', intraday: 'ひけまえ 引け前後 大引け', pts: 'ぴーてぃーえす 夜間取引', stop: 'すとっぷだか すとっぷやす ストップ高 ストップ安', newhigh: 'しんたかね 上場来高値 52週高値',
    shinshin: 'しんしんたかね 新進高値 新々高値 真新高値 新新高音 久しぶりの上場来高値', po: 'ぱーふぇくとおーだー PO 移動平均', lowvolume: 'できだかさいてい 出来高最低', stoplow: 'すとっぷやす 追証 おいしょう', minute: 'ふんあしちゃーと 一分足', minrec: 'ぜんめいがらごふんあしのきろく 分足 保存 アーカイブ ローカル', pu: 'てきじかいじ ピックアップ 適時開示',
    jigyou: 'じぎょうせいり 特別損失 撤退', ichioshi: 'いちおしけっさん 決算カレンダー 決算日', event: 'きんゆういべんと 雇用統計 CPI FOMC 日銀 経済指標', kobowari: 'こうぼわれ IPO 新規上場 初値', fundret: 'とうしんたくのねんりつりたーん 投資信託 投信 ファンド 年率 リターン オルカン S&P500 資金流入 とうしん', kessanread: 'けっさんしりょうのぜんよみ 決算短信 決算説明資料 AI活用 セキュリティ強化 一過性 急落', kessanjump: 'けっさんであげてそのごもあげたかぶ 決算ジャンプ',
    consensus: 'こんせんさす アナリスト予想', activist: 'あくてぃびすと 物言う株主 大量保有', proposals: 'あくてぃびすとのかぶぬしていあん 物言う株主 株主提案 ストラテジックキャピタル オアシス ダルトン リム AVI 増配 自社株買い 取締役選任 解任 買収防衛策', watch: 'はんどうたい 半導体 AI', search: 'かぶたんけんさくらんきんぐ', congestion: 'こーるせんたーこんざつ', selran: 'せるらん アプリ セールスランキング ゲーム',
    shinyo: 'しんようひょうかそんえきりつ 信用 追証', nisa: 'にーさ 積立 SBI', wk: 'しゅうかんとうらくろぐ 一週間', fusei: 'ふせいじつかぶ 不誠実 メモ', shoukai: 'こべつめいがらしょうかい 個別銘柄紹介 事業 セグメント 稼ぎ頭 粗利 売上比率 営業利益 意外 イメージ', kabumemosum: 'かぶめもようやく 株メモ 要約 まとめ カタリスト 半導体 OpenAI ネオクラウド', gainersyearly: 'ねんかんねあがりりつらんきんぐ テンバガー', tsetop5: 'とうしょうばいばいだいきん',
    split: 'ぶんかつ 株式分割', jukyu: 'しんようじゅきゅう 信用残', karauri5: 'からうり ショート', uchu: 'うちゅう ロケット 衛星', topix: 'とぴっくすいれかえ', soxhistory: 'そっくす はんどうたいし', seasonal: 'きせつせい アノマリー ねんまつのばいばい 年末 NISA 最速日 損出し だいはっかい 大発会 年初 始値 終値 ご祝儀相場', kenshosemiday: 'はんどうたいがつよいひ 半導体',
    kenshostoploss: 'そんぎり', kenshoc: 'とぴっくすぎゃくばりかいてんとう トピックス逆張り 逆張り 買い点灯 C案 しーあん 優良株 押し目', kenshoroundtrip: 'こがたかぶ いってこい', kenshonintendo: 'にんてんどー ニンテンドー にんだい ニンダイ ダイレクト 任天堂ダイレクト にんてんどうだいれくと', kenshoma25: 'にじゅうごにちせん 移動平均線 反発', kenshobuyback: 'じしゃかぶがい 自社株買い じしゃかぶかい 自己株 じこかぶ 自己株式取得 かいもどし 買い戻し バイバック 自粛 じしゅく 株主還元', kenshohalf: 'はんね 半値 はんがく 半額 暴落 もどる 戻る 全戻し しんよう 信用評価損益率 しんようかいざん', kenshoma25x: 'にじゅうごにちせん 移動平均線', kenshokessanstop: 'けっさん すとっぷだか', kenshoipo3m: 'あいぴーおー 新規上場 はつね しんきじょうじょう', kenshozouhai: 'ぞうはい 配当', kenshoscore2: 'てんすうづけ スコア',
    kenshopbr: 'ぴーびーあーる 低PBR', kensho1up: 'わんあっぷ', kenshokaiun: 'かいうん PER', kenshokessan: 'かいうん けっさん', kenshoshosha: 'しくりかる 商社', kenshotob: 'てぃーおーびー 買収', kenshosize: 'おおがたかぶ ちゅうがたかぶ 時価総額',
    kenshofomc: 'えふおーえむしー 利下げ 利上げ', kenshostoplow2: 'すとっぷやす すとっぷだか', kenshopts: 'けっさんのよるのぴーてぃーえす 夜間', kenshotopixout: 'とぴっくすじょがい 空売り', kenshopo: 'ぱーふぇくとおーだー PO', kenshoscore: 'てんすうづけ スコア',
    kenshostophighall: 'すとっぷだか', kenshopyramid: 'しんしんたかね 買い増し', kenshonewhigh: 'しんたかね', kensho: 'こうはいとう', kenshoshinshin3y: 'しんしんたかね', missedrakuten: 'らくてんしょうけん', missedjt: 'じぇいてぃー タバコ', kenshofermi: 'とりひきさんかしゃ フェルミ',
  };
  const $ = (i) => document.getElementById(i);
  const nav = $('tabNav'), btn = $('searchBtn');
  if (!nav || !btn) return;
  const norm = (s) => String(s).normalize('NFKC').toLowerCase().replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60)).replace(/[^\p{L}\p{N}ー%&]/gu, '');
  const label = (t) => [...t.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join('').trim();
  const items = [...nav.querySelectorAll('.tab[data-tab]')].map((t) => {
    const id = t.dataset.tab, view = $(VIEW_ID[id]), note = view && view.querySelector('.embed-note, .hint');
    const cat = t.closest('.tabgroup-cat'), grp = t.closest('.tabgroup');
    const where = (cat && cat.querySelector('.tabgroup-cat-label') || grp && grp.querySelector('.tabgroup-label') || {}).textContent || '';
    return { id, name: label(t), n: norm(label(t)), w: (WORDS[id] || '').split(' ').filter(Boolean).map(norm), note: norm(note ? note.textContent : ''), where };
  });

  // 似ている度合い(0〜1)。文字の並び(2文字ずつ)と、使っている文字の両方を見る
  const grams = (s, k) => { const a = []; for (let i = 0; i + k <= s.length; i++) a.push(s.slice(i, i + k)); return a; };
  const dice = (a, b) => { if (!a.length || !b.length) return 0; const r = b.slice(); let n = 0; for (const x of a) { const i = r.indexOf(x); if (i >= 0) { n++; r.splice(i, 1); } } return 2 * n / (a.length + b.length); };
  const like = (a, b) => dice(grams(a, 2), grams(b, 2)) * 0.5 + dice(grams(a, 1), grams(b, 1)) * 0.5;
  const one = (x, q) => x.n === q ? 120 : x.n.startsWith(q) ? 105 : x.n.includes(q) ? 95 : x.w.includes(q) ? 90 : x.w.some((w) => w.includes(q)) ? 75 : q.length > 1 && x.note.includes(q) ? 30 : 0;
  function find(text) {
    const words = text.trim().split(/[\s　]+/).map(norm).filter(Boolean), all = norm(text);
    if (!all) return [];
    let hit = items.map((x) => {
      const each = words.map((w) => one(x, w));
      return { x, s: Math.max(one(x, all), each.every(Boolean) ? Math.min(...each) : 0) };
    }).filter((h) => h.s);
    if (hit.some((h) => h.s >= 75)) hit = hit.filter((h) => h.s >= 75);     // 名前で当たったら、説明文だけの当たりは出さない
    // 名前や言い換えで当たらないときだけ、似ているタブを探す
    if (!hit.some((h) => h.s >= 75) && all.length > 2) {
      for (const x of items) {
        const v = Math.max(like(all, x.n), ...x.w.map((w) => like(all, w)));
        if (v >= 0.42) { const h = hit.find((y) => y.x === x); if (h) h.s = Math.max(h.s, 40 + v * 30); else hit.push({ x, s: 40 + v * 30, near: true }); }
      }
    }
    return hit.sort((a, b) => b.s - a.s).slice(0, 12);
  }

  // ---- 画面 ----
  const box = document.createElement('div');
  box.className = 'navSearch';
  box.innerHTML = '<div class="nsRow"><input id="tabQ" type="search" autocomplete="off" enterkeyhint="go" placeholder="タブを検索" aria-label="タブを検索" aria-controls="tabHits">' +
    '<button type="button" id="tabMic" class="barBtn" aria-pressed="false"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg><span>音声で探す</span></button></div>' +
    '<p id="tabMsg" role="status" hidden></p><div id="tabHits" hidden></div>';
  nav.prepend(box);
  const q = $('tabQ'), mic = $('tabMic'), msg = $('tabMsg'), list = $('tabHits');
  let sel = 0, hits = [];
  const say = (t) => { msg.textContent = t || ''; msg.hidden = !t; };
  function open(x) { stop(); switchTab(x.id); navOpen(false); q.value = ''; draw(); }
  function mark() { [...list.children].forEach((b, i) => b.classList.toggle('on', i === sel)); if (list.children[sel]) list.children[sel].scrollIntoView({ block: 'nearest' }); }
  function draw() {
    const on = !!norm(q.value);
    nav.classList.toggle('searching', on);
    hits = on ? find(q.value) : [];
    sel = 0;
    list.replaceChildren(...hits.map(({ x }) => {
      const b = document.createElement('button'), w = document.createElement('small');
      b.type = 'button'; b.append(x.name); w.textContent = x.where; b.append(w);
      b.onclick = () => open(x);
      return b;
    }));
    list.hidden = !hits.length;
    if (on) say(!hits.length ? '見つかりません。別の言葉で試してください。' : hits[0].near ? '同じ名前のタブは無いので、近いものを出しています。' : '');
    else if (!rec) say('');
    mark();
  }
  q.addEventListener('input', draw);
  q.addEventListener('keydown', (e) => {
    if (e.isComposing) return;                       // 変換を確定する Enter では開かない
    if (e.key === 'Enter' && hits[sel]) { e.preventDefault(); open(hits[sel].x); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, Math.min(hits.length - 1, sel + (e.key === 'ArrowDown' ? 1 : -1))); mark(); }
  });
  btn.onclick = () => { navOpen(true); q.focus(); q.select(); };
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) { e.preventDefault(); btn.onclick(); }
  });
  // 一覧を閉じたら、聞き取りも検索もやめる
  new MutationObserver(() => { if (nav.hidden) { stop(); if (q.value) { q.value = ''; draw(); } } }).observe(nav, { attributes: true, attributeFilter: ['hidden'] });

  // ---- 音声 ----
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null;
  const clean = (t) => t.replace(/[。、？！?!]/g, '').replace(/^(えっと|えーと|あの)/, '').replace(/(の?(タブ|ページ|画面))?(を|が)?(開いて|ひらいて|見せて|みせて|見たい|出して|検索して|検索|探して)?(ください)?$/, '').trim() || t;
  function stop() { if (rec) { const r = rec; rec = null; r.onend = r.onerror = r.onresult = null; try { r.abort(); } catch (e) { /* 止まっていれば何もしない */ } micState(false); } }
  function micState(on) { mic.setAttribute('aria-pressed', String(on)); mic.querySelector('span').textContent = on ? '聞き取り中' : '音声で探す'; }
  if (!SR) mic.hidden = true;
  mic.onclick = () => {
    if (rec) { stop(); say(''); return; }
    const r = rec = new SR();
    r.lang = 'ja-JP'; r.interimResults = true; r.maxAlternatives = 5;
    let got = false;
    r.onresult = (e) => {
      const res = e.results[e.results.length - 1];
      // 候補が複数あるときは、タブに一番よく当たるものを採る
      const alts = [...res].map((a) => clean(a.transcript)).map((t) => ({ t, h: find(t) })).sort((a, b) => (b.h[0] ? b.h[0].s : 0) - (a.h[0] ? a.h[0].s : 0));
      q.value = alts[0].t; draw();
      if (!res.isFinal) return;
      got = true; stop();
      // 名前や言い換えがそのまま当たったか、候補が1つだけなら、そのまま開く
      if (hits.length && !hits[0].near && (hits[0].s >= 120 || hits.length === 1 || (hits[0].s >= 90 && hits[1].s < 90))) open(hits[0].x);
    };
    r.onerror = (e) => { stop(); got = true; say({ 'not-allowed': 'マイクが許可されていません。アドレス欄の左のアイコンから許可してください。', 'service-not-allowed': 'このブラウザでは音声認識が使えません。', 'no-speech': '声が聞き取れませんでした。もう一度押して話してください。', 'audio-capture': 'マイクが見つかりません。', network: '音声認識につながりません。通信を確認してください。' }[e.error] || '音声認識が止まりました（' + e.error + '）'); };
    r.onend = () => { if (rec === r) { rec = null; micState(false); if (!got && !q.value) say('声が聞き取れませんでした。もう一度押して話してください。'); } };
    q.value = ''; draw(); micState(true); say('タブの名前や「決算」「半導体」などの言葉を話してください。');
    try { r.start(); } catch (e) { stop(); say('音声認識を始められませんでした。'); }
  };
})();
