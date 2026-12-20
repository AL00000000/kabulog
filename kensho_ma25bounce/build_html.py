# -*- coding: utf-8 -*-
"""summary.json から docs/kensho_ma25bounce.html を作る。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.load(open(ROOT / "docs" / "data_kensho_ma25bounce" / "summary.json", encoding="utf-8"))
names = json.load(open(ROOT / "short_names.json", encoding="utf-8"))


def f(v, unit="%", sign=False):
    if v is None:
        return "—"
    s = f"{v:+.2f}" if sign else f"{v}"
    cls = ""
    if sign:
        cls = "pos" if v > 0 else ("neg" if v < 0 else "")
    return f'<span class="num {cls}">{s}{unit}</span>'


def n(v):
    return f'<span class="num">{v:,}</span>'


def row(label, s, cls=""):
    return (f'<tr class="{cls}"><td class="l">{label}</td><td>{n(s["n"])}</td>'
            f'<td>{f(s["win"])}</td><td>{f(s["lose"])}</td><td>{f(s["none"])}</td>'
            f'<td>{f(s["r10_mean"], sign=True)}<br><small>中央 {f(s["r10_med"], sign=True)}</small></td>'
            f'<td>{f(s["x10_mean"], sign=True)}<br><small>勝ち {f(s["x10_beat"])}</small></td>'
            f'<td>{f(s["r20_mean"], sign=True)}<br><small>中央 {f(s["r20_med"], sign=True)}</small></td>'
            f'<td>{f(s["x20_mean"], sign=True)}<br><small>勝ち {f(s["x20_beat"])}</small></td></tr>')


HEAD = ('<tr><th class="l">区分</th><th>件数</th><th title="10営業日以内にタッチ前20日の高値を終値で上回った">反発<br>成功</th>'
        '<th title="先に終値が25日線の98%を下回った">失敗</th><th title="10営業日のうちにどちらも起きなかった">どちら<br>でもない</th>'
        '<th title="タッチ日の終値→10営業日後の終値">10日後</th><th title="同じ日数のTOPIXとの差。勝ち=TOPIXを上回った割合">10日後<br>対TOPIX</th>'
        '<th>20日後</th><th>20日後<br>対TOPIX</th></tr>')


def table(rows):
    return f'<div class="tw"><table class="m"><thead>{HEAD}</thead><tbody>{"".join(rows)}</tbody></table></div>'


P5, P23 = S["periods"]["2005"], S["periods"]["2023"]
t5, c5, t23, c23 = P5["touch"], P5["comp"], P23["touch"], P23["comp"]

main_rows = [row("2005〜 25日線タッチ", t5, "hl"), row("2005〜 比較：25日線より+5%以上上", c5),
             row("2023〜 25日線タッチ", t23, "hl"), row("2023〜 比較：25日線より+5%以上上", c23)]
n_rows = [row(f"2005〜 {k}", v) for k, v in P5["by_n"].items()] + [row(f"2023〜 {k}", v) for k, v in P23["by_n"].items()]
g_rows = [row(f"2005〜 {k}", v) for k, v in P5["by_gap"].items()] + [row(f"2023〜 {k}", v) for k, v in P23["by_gap"].items()]
y_rows = [row(f"{k}年", v) for k, v in P5["by_year"].items()]

res_lab = {"win": "成功", "lose": "失敗", "none": "どちらでもない", "short": "判定中"}
rec = []
for e in reversed(S["recent"]):
    nm = names.get(e["code"], "")
    rec.append(f'<tr><td class="l num">{e["day"]}</td><td class="l"><a href="https://kabutan.jp/stock/chart?code={e["code"]}" target="_blank" rel="noopener">{e["code"]} {nm}</a></td>'
               f'<td>{e["n"]}回目</td><td>{f(e["gap"], sign=True)}</td><td class="r-{e["res"]}">{res_lab[e["res"]]}{"（" + str(e["days"]) + "日目）" if e.get("days") else ""}</td>'
               f'<td>{f(round(e["r10"]*100,2), sign=True) if e.get("r10") is not None else "—"}</td>'
               f'<td>{f(round((e["r10"]-e["b10"])*100,2), sign=True) if e.get("r10") is not None and e.get("b10") is not None else "—"}</td></tr>')

html = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>上昇トレンド株は25日線で反発するか</title>
<style>
:root{{--bg:#F6F6F2;--surface:#fff;--surface-2:#EFEFE9;--line:#DBDBD2;--line-soft:#E8E8E1;--ink:#1B2026;--ink-2:#4E5560;--ink-3:#7C838D;--brass:#9C6B18;--pos:#2C6E4E;--neg:#A8443A;--hl:#F2EDE0}}
:root[data-theme="dark"]{{--bg:#12161A;--surface:#191E24;--surface-2:#20262D;--line:#2E353D;--line-soft:#252C33;--ink:#E9E7E1;--ink-2:#A8AEB6;--ink-3:#79808A;--brass:#DCA946;--pos:#5FB489;--neg:#D97B6D;--hl:#242019}}
@media (prefers-color-scheme:light){{:root:not([data-theme="dark"]){{}}}}
*{{box-sizing:border-box}}
body{{background:var(--bg);color:var(--ink);font-family:"Zen Kaku Gothic New","Hiragino Kaku Gothic ProN","Yu Gothic",system-ui,sans-serif;font-size:15px;line-height:1.8;margin:0}}
.wrap{{max-width:1000px;margin:0 auto;padding:0 18px 80px}}
h1{{font-size:clamp(22px,4vw,32px);margin:32px 0 6px}} h2{{font-size:19px;margin:34px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
.eyebrow{{font-size:11.5px;letter-spacing:.18em;color:var(--brass);font-weight:700}}
.sub{{color:var(--ink-2);font-size:14px}}
.def{{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--brass);padding:10px 16px;font-size:13.5px;margin:12px 0}}
.def li{{margin:2px 0}}
.key{{background:var(--surface);border:1px solid var(--line);padding:12px 16px;margin:12px 0}}
.key li{{margin:4px 0}}
.tw{{width:100%}}
table{{border-collapse:collapse;width:100%;font-size:13px;background:var(--surface);table-layout:auto}}
th,td{{border-bottom:1px solid var(--line-soft);padding:4px 6px;text-align:right;vertical-align:top}}
th{{background:var(--surface-2);font-weight:700;font-size:12px;line-height:1.3}}
td.l,th.l{{text-align:left}}
td small{{color:var(--ink-3);font-size:11px}}
.num{{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}}
.pos{{color:var(--pos)}} .neg{{color:var(--neg)}}
tr.hl td{{background:var(--hl);font-weight:700}}
.r-win{{color:var(--pos)}} .r-lose{{color:var(--neg)}} .r-none,.r-short{{color:var(--ink-3)}}
a{{color:var(--ink)}}
.note{{color:var(--ink-3);font-size:12.5px}} .mob{{display:none}}
@media (max-width:600px){{.wrap{{padding:0 8px 60px}} table{{font-size:11.5px}} th,td{{padding:3px 3px}} th{{font-size:10.5px}} .mob{{display:block}} table.m th:nth-child(n+8),table.m td:nth-child(n+8){{display:none}} td small{{font-size:10px}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-20</div>
<h1>上昇トレンド株は25日線で反発するか</h1>
<p class="note mob">スマホ幅では20日後の列を省略しています。</p>
<p class="sub">「みんなが欲しかった上昇トレンド株」を機械的に抜き出し、安値が25日線付近まで下げた日に、その後反発した割合を数えた。比べる相手は、同じ条件で25日線から+5%以上離れていた日。</p>
<div class="def"><b>ルール（2026-12-20に本人と確定）</b><ul>
<li><b>上昇トレンド</b>：前日の時点で 5日線＞25日線＞75日線（パーフェクトオーダー）、かつ25日線が20営業日前より上。さらに前20営業日の平均売買代金30億円以上・時価総額500億円以上</li>
<li><b>25日線付近（タッチ）</b>：その日の安値が25日線の98〜102%。一時的に割った日も含む。2%より深く割った日は入れない</li>
<li><b>反発成功</b>：翌日から10営業日以内に、タッチ前20営業日の高値を終値で上回る。<b>失敗</b>：それより先に終値が25日線の98%を下回る。どちらも無ければ「どちらでもない」</li>
<li><b>回数</b>：毎回数える。タッチが続く日は同じ1回、5営業日以上空いたら別の回。上昇トレンドが途切れずに続く間の何回目かも記録</li>
<li><b>比較</b>：上昇トレンドの条件を満たし、終値が25日線より5%以上上の日（成功・失敗の判定も同じ）。TOPIXは1305（2008年より前は日経平均）で、同じ日の終値→同じ日数後の終値</li>
<li>期間：タッチ日 2005-01-04〜2026-11-30 と 2023-01-04〜。25日線は終値の単純平均（値のある日だけで計算）。1日45%超の動きが前75日〜後20日にある件は分割の未調整とみて除外</li>
</ul></div>
<p class="note">注意：日足は今も上場している銘柄だけ（上場廃止した銘柄が入らない＝生き残りバイアスで、成績は実際より良く出る）。時価総額は株式数の履歴が無い期間は最古の値で代用。リターンは手数料・税を引かない終値ベース。</p>

<h2>結果</h2>
<div class="key" id="key">KEYPOINTS</div>
{table(main_rows)}

<h2>何回目のタッチか</h2>
<p class="sub">上昇トレンドが続く間の1回目・2回目・3回目以降。</p>
{table(n_rows)}

<h2>タッチした日の終値が25日線の上か下か</h2>
{table(g_rows)}

<h2>年ごと（25日線タッチ）</h2>
{table(y_rows)}

<h2>直近のタッチ300件</h2>
<p class="note">25日線との差＝タッチした日の終値が25日線から何%離れているか。10日後の欄はタッチ日の終値からの騰落率。</p>
<div class="tw"><table><thead><tr><th class="l">日付</th><th class="l">銘柄</th><th>回数</th><th>終値と<br>25日線の差</th><th>判定</th><th>10日後</th><th>対<br>TOPIX</th></tr></thead><tbody>{"".join(rec)}</tbody></table></div>
<p class="note">作成 {S["generated"]}・自動更新なし</p>
</div></body></html>"""

kp = json.load(open(ROOT / "kensho_ma25bounce" / "keypoints.json", encoding="utf-8")) if (ROOT / "kensho_ma25bounce" / "keypoints.json").exists() else []
html = html.replace("KEYPOINTS", "<ul>" + "".join(f"<li>{k}</li>" for k in kp) + "</ul>" if kp else "")
(ROOT / "docs" / "kensho_ma25bounce.html").write_text(html, encoding="utf-8")
print("ok", len(html))
