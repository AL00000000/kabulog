# -*- coding: utf-8 -*-
"""cross.json から docs/kensho_ma25cross.html を作る。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.load(open(ROOT / "docs" / "data_kensho_ma25bounce" / "cross.json", encoding="utf-8"))
KP = ROOT / "kensho_ma25bounce" / "keypoints_cross.json"
kp = json.load(open(KP, encoding="utf-8")) if KP.exists() else []
RW = json.load(open(ROOT / "docs" / "data_kensho_ma25bounce" / "cross_rw.json", encoding="utf-8"))


def pct(v):
    return "—" if v is None else f'<span class="num">{v}%</span>'


def sg(v):
    if v is None:
        return "—"
    c = "pos" if v > 0 else ("neg" if v < 0 else "")
    return f'<span class="num {c}">{v:+.2f}%</span>'


LAB = {"above_up": "上から・25日線上向き", "above_down": "上から・25日線下向き",
       "below_up": "下から・25日線上向き", "below_down": "下から・25日線下向き"}
BRK = {"above": "breakdown", "below": "breakup"}

HEAD = ('<tr><th class="l">近づき方</th><th>件数</th><th title="来た側へ3%以上戻った">反発</th>'
        '<th title="上から来たら下抜け(-3%未満)、下から来たら上抜け(+3%超)">抜けた</th><th>どちら<br>でもない</th>'
        '<th title="近づいた日の終値→10営業日後">10日後</th><th title="同じ日から同じ日数のTOPIXの騰落率の平均。勝ち=上回った割合">TOPIX</th>'
        '<th class="c" title="同じ銘柄条件で、終値が25日線から5%以上離れていた日の、10日後の騰落率と同じ期間のTOPIX">比較の<br>10日後</th></tr>')


def tp(s, k):
    """同じ期間のTOPIXの平均 = 銘柄の平均 - 差の平均"""
    return None if s[f"r{k}_mean"] is None or s[f"x{k}_mean"] is None else round(s[f"r{k}_mean"] - s[f"x{k}_mean"], 2)


def main_rows(p):
    rows = []
    for key, lab in LAB.items():
        e, c = p[key]["ev"], p[key]["comp"]
        side = key.split("_")[0]
        rows.append(f'<tr><td class="l">{lab}</td><td><span class="num">{e["n"]:,}</span></td><td>{pct(e["bounce"])}</td>'
                    f'<td>{pct(e[BRK[side]])}</td><td>{pct(e["none"])}</td><td>{sg(e["r10_mean"])}<br><small>中央 {sg(e["r10_med"])}</small></td>'
                    f'<td>{sg(tp(e, 10))}<br><small>勝ち {pct(e["x10_beat"])}</small></td><td class="c">{sg(c["r10_mean"])}<br><small>TOPIX {sg(tp(c, 10))}・{c["n"]:,}件</small></td></tr>')
    return "".join(rows)


RLAB = {"bounce": "反発した", "breakup": "上抜けした", "breakdown": "下抜けした", "none": "どちらでもない"}


def res_rows(p):
    rows = []
    for key, lab in LAB.items():
        side = key.split("_")[0]
        for r in ("bounce", BRK[side], "none"):
            s = p[key]["by_res"][r]
            rows.append(f'<tr><td class="l">{lab}</td><td class="l">{RLAB[r]}</td><td><span class="num">{s["n"]:,}</span></td>'
                        f'<td>{sg(s["r10_mean"])}</td><td>{sg(tp(s, 10))}</td><td>{sg(s["r20_mean"])}</td><td>{sg(tp(s, 20))}</td></tr>')
    return "".join(rows)


def year_rows():
    rows = []
    ys = sorted(set(S["by_year"]["above"]) | set(S["by_year"]["below"]))
    for y in ys:
        a = S["by_year"]["above"].get(y); b = S["by_year"]["below"].get(y)
        f = lambda s, k: pct(s[k]) if s else "—"
        rows.append(f'<tr><td class="l num">{y}</td><td><span class="num">{a["n"] if a else 0:,}</span></td><td>{f(a,"bounce")}</td><td>{f(a,"breakdown")}</td>'
                    f'<td><span class="num">{b["n"] if b else 0:,}</span></td><td>{f(b,"bounce")}</td><td>{f(b,"breakup")}</td></tr>')
    return "".join(rows)


P5, P23 = S["periods"]["2005"], S["periods"]["2023"]


def rw_rows():
    rows = []
    for st, pl in (("2005", "2005〜"), ("2023", "2023〜")):
        for key, lab in LAB.items():
            r = RW[st][key]
            d = round(r["real"] - r["rw"], 1)
            rows.append(f'<tr><td class="l">{pl} {lab}</td><td><span class="num">{r["gap"]:+.2f}%</span></td><td>{pct(r["real"])}</td><td>{pct(r["rw"])}</td><td><span class="num neg">{d:+.1f}pt</span></td></tr>')
    return "".join(rows)
html = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>25日線に近づいた株は抜けるか跳ね返るか</title>
<style>
:root{{--bg:#F6F6F2;--surface:#fff;--surface-2:#EFEFE9;--line:#DBDBD2;--line-soft:#E8E8E1;--ink:#1B2026;--ink-2:#4E5560;--ink-3:#7C838D;--brass:#9C6B18;--pos:#2C6E4E;--neg:#A8443A}}
:root[data-theme="dark"]{{--bg:#12161A;--surface:#191E24;--surface-2:#20262D;--line:#2E353D;--line-soft:#252C33;--ink:#E9E7E1;--ink-2:#A8AEB6;--ink-3:#79808A;--brass:#DCA946;--pos:#5FB489;--neg:#D97B6D}}
*{{box-sizing:border-box}}
body{{background:var(--bg);color:var(--ink);font-family:"Zen Kaku Gothic New","Hiragino Kaku Gothic ProN","Yu Gothic",system-ui,sans-serif;font-size:15px;line-height:1.8;margin:0}}
.wrap{{max-width:1000px;margin:0 auto;padding:0 18px 80px}}
h1{{font-size:clamp(22px,4vw,32px);margin:32px 0 6px}} h2{{font-size:19px;margin:34px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
.eyebrow{{font-size:11.5px;letter-spacing:.18em;color:var(--brass);font-weight:700}}
.sub{{color:var(--ink-2);font-size:14px}}
.def{{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--brass);padding:10px 16px;font-size:13.5px;margin:12px 0}}
.def li,.key li{{margin:3px 0}}
.key{{background:var(--surface);border:1px solid var(--line);padding:12px 16px;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:13px;background:var(--surface)}}
th,td{{border-bottom:1px solid var(--line-soft);padding:4px 6px;text-align:right;vertical-align:top}}
th{{background:var(--surface-2);font-weight:700;font-size:12px;line-height:1.3}}
td.l,th.l{{text-align:left}}
td small{{color:var(--ink-3);font-size:11px}}
.num{{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}}
.pos{{color:var(--pos)}} .neg{{color:var(--neg)}}
.note{{color:var(--ink-3);font-size:12.5px}} .mob{{display:none}}
@media (max-width:600px){{.wrap{{padding:0 8px 60px}} table{{font-size:11.5px}} th,td{{padding:3px 3px}} th{{font-size:10.5px}} td small{{font-size:10px}} .mob{{display:block}} th.c,td.c{{display:none}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-20</div>
<h1>25日線に近づいた株は抜けるか跳ね返るか</h1>
<p class="sub">株価が25日線のそばまで来た日に、その後<b>上に抜けたか・下に抜けたか・来た側へ跳ね返ったか・どちらでもないか</b>を数えた。上から近づいた場合と下から近づいた場合、25日線が上向きか下向きかで分けている。</p>
<div class="def"><b>ルール（2026-12-20に本人と確定）</b><ul>
<li><b>近づいた日（1件）</b>：その日の高値〜安値が25日線の98〜102%の帯にかかった日。帯にかかる日が続く間は同じ1回、5営業日以上空いたら別の回</li>
<li><b>どちら側から</b>：前日の終値が帯より上なら「上から」、帯より下なら「下から」</li>
<li><b>判定</b>（翌日から10営業日以内に、終値で先に起きたもの）：上から来た → 25日線の+3%超＝反発、-3%未満＝下抜け。下から来た → -3%未満＝反発、+3%超＝上抜け。どれも無し＝どちらでもない</li>
<li><b>銘柄</b>：前20営業日の平均売買代金30億円以上・前日の時価総額500億円以上の全銘柄。前日の25日線が20営業日前より上なら「上向き」</li>
<li><b>比較</b>：同じ銘柄条件で、終値が25日線から5%以上離れていた日（上側・下側、上向き・下向き別）の10日後の騰落率と、同じ期間のTOPIX。TOPIXは1305（2008年より前は日経平均）</li>
<li>期間：近づいた日 2005-01-04〜2026-11-30 と 2023-01-04〜。25日線は値のある日だけで計算。1日45%超の動きが前75日〜後20日にある件は除外</li>
</ul></div>
<p class="note">注意：日足は今も上場している銘柄だけ（生き残りバイアス）。騰落率は近づいた日の終値から、手数料・税なし。</p>

<h2>結果</h2>
<div class="key">{"<ul>" + "".join(f"<li>{k}</li>" for k in kp) + "</ul>" if kp else ""}</div>
<p class="note mob">スマホ幅では「比較の10日後」の列を省略しています。</p>
<h3 class="sub">2005〜2026</h3>
<table><thead>{HEAD}</thead><tbody>{main_rows(P5)}</tbody></table>
<h3 class="sub">2023〜2026</h3>
<table><thead>{HEAD}</thead><tbody>{main_rows(P23)}</tbody></table>

<h2>ランダムに動いた場合との比較</h2>
<p class="sub">近づいた日の終値は、来た側に約1.9%寄っている。反発の線（同じ側の3%）までは約1%、抜けの線（反対側の3%）までは約5%で、<b>反発の方が近い</b>。そこで「上下どちらにも同じ確率で動く」とした場合に反発が先に来る割合（(3%＋寄り幅)÷6%を1件ずつ平均）と、実際を比べた。どちらでもないを除いた、決着した件の中の割合。</p>
<table><thead><tr><th class="l">近づき方</th><th title="近づいた日の終値と25日線の差(中央値)">終値の<br>位置</th><th>実際の<br>反発</th><th>ランダム<br>なら</th><th>差</th></tr></thead><tbody>{rw_rows()}</tbody></table>
<p class="note">ランダムの値は、25日線の傾きや値動きの大きさの変化を無視した粗い目安（推論の材料）。</p>

<h2>判定ごとのその後（2005〜）</h2>
<p class="note">結果が分かってから分けた数字なので、売買には使えない（後知恵）。「抜けた・反発したあと、さらに続いたか」を見るためのもの。</p>
<table><thead><tr><th class="l">近づき方</th><th class="l">判定</th><th>件数</th><th>10日後</th><th>10日後<br>TOPIX</th><th>20日後</th><th>20日後<br>TOPIX</th></tr></thead><tbody>{res_rows(P5)}</tbody></table>

<h2>年ごと</h2>
<table><thead><tr><th class="l">年</th><th>上から<br>件数</th><th>反発</th><th>下抜け</th><th>下から<br>件数</th><th>反発</th><th>上抜け</th></tr></thead><tbody>{year_rows()}</tbody></table>
<p class="note">作成 {S["generated"]}・自動更新なし</p>
</div></body></html>"""
(ROOT / "docs" / "kensho_ma25cross.html").write_text(html, encoding="utf-8")
print("ok", len(html))
