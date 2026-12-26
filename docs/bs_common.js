// 売掛金・のれんチェック／過去事例のページで共通に使う描画。
const BS = (() => {
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const num = (v, d = 1) => v == null ? "—" : Number(v).toLocaleString("ja-JP", { minimumFractionDigits: d, maximumFractionDigits: d });
  const oku = v => v == null ? "—" : (Math.abs(v) >= 10000 ? num(v / 10000, 1) + "兆" : num(v, Math.abs(v) >= 10 ? 0 : 1) + "億");
  const pct = v => v == null ? "—" : (v >= 0 ? "+" : "") + num(v * 100, 0) + "%";
  const mkt = x => `<td class="n mk" title="時価総額（株探・${esc(x.市場_取得日 || "")}時点）">${oku(x.時価総額_億円)}</td>` +
    `<td class="n mk" title="売買代金の直近20営業日平均（株探・${esc(x.市場_取得日 || "")}時点）">${oku(x.売買代金20日_億円)}</td>`;

  // 有報（通期）の行だけで回収日数を出す。四半期・半期は累計の売上なので出さない。
  function days(r) {
    if (!r.売掛金 || !r.売上 || !String(r.書類).startsWith("有報")) return null;
    return r.売掛金 / r.売上 * 365;
  }

  function histTable(rows, evDate) {
    if (!rows || !rows.length) return '<p class="small">EDINETの書類が見つからない（2016年12月より前の提出はEDINETのAPIで取れない。上場前・上場廃止後も無い）。</p>';
    const tr = rows.map(r => {
      const after = evDate && r.提出日 > evDate;
      const d = days(r);
      const gw = r.のれん != null && r.純資産 ? r.のれん / r.純資産 : null;
      return `<tr class="${after ? "after" : ""}${String(r.書類).startsWith("有報") ? " fy" : ""}">
        <td class="l" title="提出日 ${esc(r.提出日)}・書類ID ${esc(r.書類ID)}">${esc(r.期末 || "")}<span class="meta">${esc(r.書類)}</span></td>
        <td class="n" title="売上（四半期・半期はその期の累計）">${oku(r.売上)}</td>
        <td class="n" title="売上債権（受取手形・売掛金・契約資産の合計）">${oku(r.売掛金)}</td>
        <td class="n" title="売掛金÷売上×365（有報の行だけ）">${d == null ? "—" : num(d, 0) + "日"}</td>
        <td class="n">${oku(r.のれん)}</td>
        <td class="n" title="のれん÷純資産">${gw == null ? "—" : num(gw * 100, 0) + "%"}</td>
        <td class="n">${oku(r.純資産)}</td>
        <td class="n hide-s" title="減損損失（のれん以外の固定資産の分も含む合計）">${oku(r.減損損失)}</td></tr>`;
    }).join("");
    return `<div class="chart">${chart(rows, evDate)}</div>
      <table class="hist"><thead><tr><th class="l">期末</th><th title="売上">売上</th><th title="売上債権">売掛金</th><th title="回収日数">回収</th><th>のれん</th><th title="のれん÷純資産">の/純</th><th>純資産</th><th class="hide-s" title="減損損失">減損</th></tr></thead><tbody>${tr}</tbody></table>
      <p class="small">EDINETの有報・四半期報告書・半期報告書から（連結が無ければ単体）。${evDate ? "発覚・公表より後に出た書類は薄く表示。" : ""}訂正があった期は最新の訂正の数字。</p>`;
  }

  // 有報の行で、売上・売掛金・のれんを最初の年=100として線にする
  function chart(rows, evDate) {
    const fy = rows.filter(r => String(r.書類).startsWith("有報") && r.期末);
    if (fy.length < 2) return "";
    const W = 560, H = 150, P = 30;
    const series = [["売上", "var(--slate)"], ["売掛金", "var(--neg)"], ["のれん", "var(--brass)"]];
    const lines = [], all = [];
    for (const [k, col] of series) {
      const base = fy.find(r => r[k] > 0);
      if (!base) continue;
      const pts = fy.map((r, i) => r[k] == null ? null : [i, r[k] / base[k] * 100]);
      pts.forEach(p => p && all.push(p[1]));
      lines.push([k, col, pts]);
    }
    if (!all.length) return "";
    const mx = Math.max(...all, 100), mn = Math.min(...all, 100);
    const x = i => P + i * (W - P - 8) / (fy.length - 1);
    const y = v => H - 18 - (v - mn) / ((mx - mn) || 1) * (H - 30);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="売上・売掛金・のれんの推移（最初の年=100）">`;
    s += `<line x1="${P}" x2="${W - 8}" y1="${y(100)}" y2="${y(100)}" stroke="var(--line)" stroke-dasharray="3 3"/>`;
    s += `<text x="2" y="${y(100) + 4}" font-size="10" fill="var(--ink-3)">100</text>`;
    fy.forEach((r, i) => {
      s += `<text x="${x(i)}" y="${H - 4}" font-size="10" text-anchor="middle" fill="${evDate && r.提出日 > evDate ? "var(--ink-3)" : "var(--ink-2)"}">${esc(r.期末.slice(2, 7))}</text>`;
    });
    if (evDate) {
      const i = fy.findIndex(r => r.提出日 > evDate);
      if (i > 0) s += `<line x1="${(x(i) + x(i - 1)) / 2}" x2="${(x(i) + x(i - 1)) / 2}" y1="6" y2="${H - 16}" stroke="var(--neg)" stroke-dasharray="2 3"/><text x="${(x(i) + x(i - 1)) / 2 + 3}" y="14" font-size="10" fill="var(--neg)">発覚・公表</text>`;
    }
    for (const [k, col, pts] of lines) {
      const d = pts.map((p, i) => p ? `${pts.slice(0, i).some(Boolean) ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}` : "").join("");
      s += `<path d="${d}" fill="none" stroke="${col}" stroke-width="2"/>`;
      const last = [...pts].reverse().find(Boolean);
      if (last) s += `<text x="${x(last[0]) - 2}" y="${y(last[1]) - 5}" font-size="10" text-anchor="end" fill="${col}">${k} ${num(last[1], 0)}</text>`;
    }
    return s + "</svg>";
  }

  return { esc, num, oku, pct, mkt, histTable };
})();
