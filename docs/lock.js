"use strict";
/* 🔒タブ共通の鍵画面。<body data-src="暗号化済みデータ"> のページから読み込む */
(() => {
  document.head.insertAdjacentHTML("beforeend", `<style>body{margin:0;background:#14161c;color:#e4e6eb;font:15px/1.8 'Yu Gothic',system-ui,sans-serif}form{max-width:340px;margin:12vh auto 0;padding:22px;border:1px solid #333844;border-radius:12px;background:#1a1d25}h1{font-size:17px;margin:0 0 8px}p{margin:0 0 10px;font-size:13px;color:#9aa0ab}input,button{box-sizing:border-box;width:100%;font:inherit;font-size:18px;padding:10px;border-radius:8px;border:1px solid #4a5060;background:#21252f;color:inherit;margin-bottom:8px}button{cursor:pointer;border-color:#e8b23d;color:#e8b23d}#err{min-height:1.8em;color:#ef8f8f;margin:0}</style>`);
  document.body.innerHTML = `<form id="f"><h1></h1><p id="msg"></p><input id="i" autocomplete="off"><button>開く</button><p id="err" role="alert"></p></form>`;
  document.querySelector("h1").textContent = document.title;
  // 中身は暗号化済み。端末に登録した鍵とパスワードの両方がそろわないと復号できない。
  const LS = "kensho_pts_key", SS = "kensho_pts_pw", $ = id => document.getElementById(id), enc = new TextEncoder();
  const get = (s, k) => { try { return s.getItem(k); } catch { return null; } }, set = (s, k, v) => { try { s.setItem(k, v); } catch {} };
  const find = s => (String(s).match(/(?:^|k=)\s*([0-9a-f]{64})\s*$/i) || [])[1];
  let key = find(location.hash) || get(localStorage, LS);
  if (find(location.hash)) { set(localStorage, LS, key); history.replaceState(null, "", location.pathname); }
  function draw() {
    $("msg").textContent = key ? "パスワードを入れてください。" : "この端末はまだ登録されていません。PCにある登録ページのリンクかQRコードで開くか、鍵をここに貼ってください。";
    $("i").type = key ? "password" : "text"; $("i").inputMode = key ? "numeric" : "text"; $("i").value = "";
    $("i").setAttribute("aria-label", key ? "パスワード" : "鍵"); document.querySelector("button").textContent = key ? "開く" : "登録する";
  }
  async function open(pw) {
    const r = await fetch(document.body.dataset.src, { cache: "no-cache" });
    if (!r.ok) throw new Error("load");
    const b = new Uint8Array(await r.arrayBuffer());
    const base = await crypto.subtle.importKey("raw", Uint8Array.from(key.match(/../g), h => parseInt(h, 16)), "HKDF", false, ["deriveKey"]);
    const aes = await crypto.subtle.deriveKey({ name: "HKDF", hash: "SHA-256", salt: enc.encode("kensho_pts"), info: enc.encode(pw) }, base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    const z = await crypto.subtle.decrypt({ name: "AES-GCM", iv: b.slice(0, 12) }, aes, b.slice(12));
    const html = await new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
    set(sessionStorage, SS, pw);
    document.open(); document.write(html); document.close();
  }
  const fail = e => { $("err").textContent = e.message === "load" ? "データを読み込めませんでした。" : "パスワードが違います。"; $("i").select(); };
  $("f").onsubmit = e => {
    e.preventDefault(); $("err").textContent = "";
    const v = $("i").value.normalize("NFKC").trim();
    if (key) return void open(v).catch(fail);
    key = find(v); if (!key) { $("err").textContent = "鍵の形が違います。"; return; }
    set(localStorage, LS, key); draw();
  };
  draw();
  const pw = get(sessionStorage, SS); if (key && pw) open(pw).catch(() => { try { sessionStorage.removeItem(SS); } catch {} });
})();
