# -*- coding: utf-8 -*-
"""バックテスト試行錯誤（A案・B案・C案）のまとめページを作る。
逆張り微反発売り（2026-12-23追加）は c2_export.py の結果を tab_data.json の rows（c2・c2_t・c2_mdd）・curve.C2・c2w に入れたもの。
tab_data.json は export_tab.py 相当の計算結果（起点ごとの成績と、2010年からの週次の資産推移）。"""
import json, re
from d1_part import d1_section
from pathlib import Path
B = Path(__file__).parent
D = json.load(open(B/'tab_data.json'))
css = re.search(r'<style>(.*?)</style>', open(B.parent/'docs'/'kensho_stoploss.html', encoding='utf-8').read(), re.S).group(1)
css = css.split('/* ---- 持ち続けとの比で塗り分け')[0] + css[css.find('/* ---- 表：左端'):] if '/* ---- 表：左端' in css else css
rows = D['rows']
D1 = json.load(open(B/'d1_data.json'))   # d1_data.json：新高値お宝選別（D-1）の計算結果。作り方は newhigh/ のスクリプト（2026-12-26追加）
for r, q in zip(rows, D1['rows']):
    assert r['y'] == q['y']; r.update(q)
TL = json.load(open(B/'timeline.json'))   # timeline.py：2010〜2026年の通しで、いつ何を持っていたか
def md(d): return d[:7].replace('-', '/')
def tl_c(key):
    h = f'<details class="more"><summary>いつ何を持っていたか（2010〜2026年の通し）</summary><p class="tl-n">個別株を持っていた日は全体の{TL[key]["share_days"]}%。それ以外の日はTOPIXを100%持っていた。下は個別株を持っていた期間ごとの中身。「割合」は総資産に対する割合で、100%を超えた分は信用。</p><ol class="tl">'
    for e in TL[key]['eps']:
        span = md(e['a']) if md(e['a']) == md(e['b']) else f'{md(e["a"])}〜{md(e["b"])}'
        h += (f'<li><b>{span}</b>（{e["days"]}営業日）<br>個別株 平均{e["avg"]}%（最大{e["mx"]}%）・TOPIX 平均{e["tpx"]}%<br>'
              f'買った銘柄{e["n"]}（うち利益{e["win"]}、平均{e["ret"]:+.0f}%）：{"、".join(e["names"])}など<br>'
              f'この間の資産 {e["navchg"]:+.0f}%（TOPIX {e["tchg"]:+.0f}%）</li>')
    return h + '</ol></details>'
def tl_a():
    h = '<details class="more"><summary>いつ何を持っていたか（2010〜2026年の通し）</summary><p class="tl-n">年ごとの、個別株の割合の平均（総資産に対する%、100%を超えた分は信用）と、平均して多く持っていた4銘柄（カッコ内はその年の平均の割合）。残りは現金（借入）。TOPIXは持たない。</p><ol class="tl">'
    for r in TL['A1']:
        h += (f'<li><b>{r["y"]}年</b>：個別株 平均{r["avg"]}%（{r["mn"]}〜{r["mx"]}%）・約{r["n"]}銘柄・資産 {r["ret"]:+.0f}%<br>'
              + '、'.join(f'{n}（{w}%）' for n, w in r['top']) + '</li>')
    return h + '</ol></details>'
def pct(x): return f'{x*100:+.0f}%'
def pt(x):
    v = x*100; cls = 'pos' if v > 0.5 else ('neg' if v < -0.5 else '')
    return f'<td class="n {cls}">{v:+.0f}</td>'
def table(key, tkey, mdd):
    h = '<div class="scroll"><table><thead><tr><th>起点（各年の最初の営業日から2年）</th><th>戦略</th><th>TOPIX</th><th>対TOPIX（pt）<br><span style="font-weight:400">戦略％−TOPIX％</span></th><th>最大の下落</th></tr></thead><tbody>'
    for r in rows:
        h += f'<tr><td>{r["y"]}年</td><td class="n">{pct(r[key])}</td><td class="n">{pct(r[tkey])}</td>{pt(r[key]-r[tkey])}<td class="n">{r[mdd]*100:.0f}%</td></tr>'
    return h + '</tbody></table></div>'
def summary(key, tkey):
    x = [r[key]-r[tkey] for r in rows]
    return sum(x)/len(x)*100, sum(v > 0 for v in x), min(x)*100
sa, sc, sb, s2 = summary('a','a_t'), summary('c','t'), summary('b','b_t'), summary('c2','c2_t')
cur = D['curve']
cur['D1'] = D1['curve']
last = {k: cur[k][-1] for k in ['A1','C1','C2','B','TOPIX','N225','D1']}
d21 = sum((r['c2']-r['c'])*100 for r in rows)/len(rows)
ex = next(r for r in rows if r['y'] == 2012)   # 「pt」の説明に使う例
ex_s, ex_t = ex['c2'], ex['c2_t']
def levtable():
    h = '<div class="scroll"><table><thead><tr><th>形</th><th>上限</th><th>16起点の平均（対TOPIX）</th><th>勝ち</th><th>最悪</th><th>最大の下落</th><th>2010年から通し</th><th>委託保証金率の最低</th><th>20%割れ（追証）</th></tr></thead><tbody>'
    for r in D['lev']:
        hl = ' style="font-weight:700"' if (r['name'], r['cap']) == ('逆張り微反発売り', '150%') else ''
        h += (f'<tr{hl}><td>{r["name"]}</td><td>{r["cap"]}</td><td class="n pos">{r["avg"]:+.1f}pt</td><td class="n">{r["win"]}/16</td>'
              f'<td class="n neg">{r["worst"]:+.0f}pt</td><td class="n">{r["mdd"]}%</td><td class="n">+{r["full"]:,}%</td>'
              f'<td class="n">{r["mmin"]:.0f}%<br><span class="small">{r["mdate"]}・建て{r["mgross"]}%</span></td><td class="n">{r["under20"]}日</td></tr>')
    return h + '</tbody></table></div>'

html = f'''<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>バックテスト試行錯誤</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{css}
td.pos{{color:var(--pos)}} td.neg{{color:var(--neg)}}
:root{{--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#8e5cf0;--ctx:#8a8f98}}
:root[data-theme="dark"]{{--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#a07cf7;--ctx:#7787a5}}
.chart svg{{touch-action:pan-y}}
.chart .hd{{cursor:ew-resize}} .chart .hd:focus{{outline:none}} .chart .hd:focus-visible .knob{{stroke:var(--ink);stroke-width:2}}
.range{{background:var(--surface);border:1px solid var(--line);border-radius:3px;padding:10px 14px;margin:10px 0 4px}}
.range .rh{{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 14px;font-size:13px;color:var(--ink-2)}}
.range .rh b{{color:var(--ink);font-family:"IBM Plex Mono",monospace}}
.range button{{font:inherit;font-size:12px;color:var(--ink-2);background:transparent;border:1px solid var(--line);border-radius:3px;padding:2px 10px;cursor:pointer}}
.range button:hover{{color:var(--ink);border-color:var(--brass)}}
.range table{{margin-top:6px}} .range td:first-child,.range th:first-child{{min-width:90px}}
.range i{{display:inline-block;width:14px;height:2px;vertical-align:middle;margin-right:6px}}
.rk{{font-size:13px;font-variant-numeric:tabular-nums}}
.folds{{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}}
.plans{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin:14px 0 6px;align-items:start}}
.plan{{background:var(--surface);border:1px solid var(--line);border-top:3px solid var(--c);border-radius:3px;padding:10px 14px}}
.plan .pn{{font-family:"IBM Plex Mono",monospace;font-weight:700;color:var(--c);font-size:14px}}
.plan .pt{{font-weight:700;color:var(--ink);font-size:14px;margin:4px 0 6px;line-height:1.5}}
.plan .more{{margin-top:8px;border-top:1px solid var(--line);padding-top:6px}}
.plan .more>summary{{cursor:pointer;list-style:none;font-size:12.5px;color:var(--brass);padding:2px 0}}
.plan .more>summary::-webkit-details-marker{{display:none}}
.plan .more>summary::after{{content:" ▸"}} .plan .more[open]>summary::after{{content:" ▾"}}
.plan .more ul{{margin:6px 0 0 1.1em;padding:0;font-size:12.5px;color:var(--ink-2);line-height:1.7}}
.plan .more li{{margin:4px 0}}
.plan .tl-n{{font-size:12px;color:var(--ink-3);margin:6px 0 4px;line-height:1.6}}
.plan ol.tl{{list-style:none;margin:4px 0 0;padding:0}}
.plan ol.tl li{{border-top:1px dashed var(--line);padding:6px 0;font-size:12px;line-height:1.65;color:var(--ink-2)}}
.plan ol.tl b{{color:var(--ink)}}
@media (max-width:620px){{.plans{{grid-template-columns:1fr 1fr;gap:8px}} .plan-pad{{display:none}} .plan{{padding:10px 10px}} .plan .pt{{font-size:13px}} .plan .pd,.plan .more ul{{font-size:12px}}}}
.plan .pd{{font-size:12.5px;color:var(--ink-2);line-height:1.7}}
.fold{{flex:1 1 100%}}
.fold>summary{{display:inline-block;cursor:pointer;list-style:none;font-size:13px;color:var(--ink-2);border:1px solid var(--line);border-radius:3px;padding:5px 12px;background:var(--surface)}}
.fold>summary::-webkit-details-marker{{display:none}}
.fold>summary::after{{content:" ▸";color:var(--brass)}}
.fold[open]>summary::after{{content:" ▾"}}
.fold>summary:hover{{color:var(--ink);border-color:var(--brass)}}
.fold>summary:focus-visible{{outline:2px solid var(--brass);outline-offset:2px}}
.fold[open]>.rule{{margin-top:8px}}
.rk .rkh,.rk .rkr{{display:grid;grid-template-columns:3.2em minmax(5em,1.4fr) 1fr 1fr 1.3fr;align-items:center;gap:8px;padding:0 10px}}
.rk .rkh{{font-size:11.5px;color:var(--ink-3);border-bottom:1px solid var(--line);padding-bottom:6px}}
.rk .rkh span:nth-child(n+3),.rk .rkr span:nth-child(n+3){{text-align:right}}
.rk .rkb{{position:relative}}
.rk .rkr{{position:absolute;left:0;right:0;top:0;height:34px;border-bottom:1px solid var(--line);transition:transform .35s ease}}
.rk .rkn{{color:var(--ink-3);font-family:"IBM Plex Mono",monospace}}
.rk .pos{{color:var(--pos,#338ced)}} .rk .neg{{color:var(--neg,#e5484d)}}
@media (prefers-reduced-motion:reduce){{.rk .rkr{{transition:none}}}}
.chart{{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:3px;padding:12px 8px 6px;margin:18px 0}}
.chart svg{{display:block;width:100%;height:auto}}
.chart .grid line{{stroke:var(--line-soft);stroke-width:1}}
.chart .ax text{{fill:var(--ink-3);font-size:11px;font-family:"IBM Plex Mono",monospace}}
.chart .lab{{font-size:12px;fill:var(--ink);font-weight:700}}
.tip{{position:absolute;pointer-events:none;background:var(--surface-2);border:1px solid var(--line);border-radius:3px;padding:8px 10px;font-size:12px;line-height:1.6;color:var(--ink);display:none;white-space:nowrap;box-shadow:var(--shadow)}}
.tip i{{display:inline-block;width:10px;height:2px;vertical-align:middle;margin-right:6px}}
.keys{{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;color:var(--ink-2);margin:6px 4px 0}}
.keys i{{display:inline-block;width:18px;height:2px;vertical-align:middle;margin-right:6px}}
.rule{{background:var(--surface);border:1px solid var(--line);border-radius:3px;padding:6px 18px;margin:14px 0}}
.rule li{{font-size:14px}}
</style>
</head>
<body><div class="wrap">
<header class="top">
<div class="eyebrow">BACKTEST · 2010–2026 · 東証</div>
<h1>バックテスト試行錯誤</h1>
<p class="sub">TOPIXと日経平均にはっきり勝つ売買ルールを、A案（上場来高値の買い上がり）・B案（強い業種を持つ）・C案（優良株の逆張り）から試行錯誤した。そのうち<b>2010〜2025年の16起点で平均してTOPIXに勝ったもの</b>をまとめた。売買手数料0・信用の買方金利年2.8%（SBI）で計算。</p>
<div class="cards">
 <div class="card" style="--c:var(--s1)"><div class="lbl">逆張り微反発売り 急落で個別株へ、戻ったら全部TOPIXへ<br>16起点の平均（対TOPIX、2年間の騰落率の差）</div><div class="big">+{s2[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {s2[1]}/16・最悪 {s2[2]:+.0f}pt</div></div>
 <div class="card" style="--c:var(--s3)"><div class="lbl">逆張り+30%売り 急落時だけ優良株の押し目を買う<br>16起点の平均（対TOPIX、2年間の騰落率の差）</div><div class="big">+{sc[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {sc[1]}/16・最悪 {sc[2]:+.0f}pt</div></div>
 <div class="card" style="--c:var(--s2)"><div class="lbl">A-1 上場来高値の大型株を買い増す<br>16起点の平均（対TOPIX、2年間の騰落率の差）</div><div class="big">+{sa[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {sa[1]}/16・最悪 {sa[2]:+.0f}pt</div></div>
 <div class="card" style="--c:var(--brass)"><div class="lbl">2010年1月から通しで持った場合<br>逆張り微反発売り ／ TOPIX ／ 日経平均</div><div class="big">{(last["C2"]-1)*100:+.0f}<span style="font-size:16px">%</span></div><div class="foot">逆張り+30%売り {(last["C1"]-1)*100:+.0f}% ・TOPIX {(last["TOPIX"]-1)*100:+.0f}% ・日経 {(last["N225"]-1)*100:+.0f}%</div></div>
</div>
<div class="plans">
<div class="plan" style="--c:var(--s1)"><div class="pn">逆張り微反発売り</div><div class="pt">急落したら優良株へ乗り換え、相場が戻ったら全部TOPIXに戻す</div>
<div class="pd">普段はTOPIXを100%。TOPIXが高値から−15%以上下げたら、大きく下げた優良株を買う。TOPIXが高値から−10%以内に戻った日に全部売ってTOPIXへ。</div>
<details class="more"><summary>詳しいルール</summary><ul>
<li><b>買う日</b>：TOPIXが高値から<b>−15%以下</b>の日だけ。</li>
<li><b>TOPIXの高値からの下げ</b>：TOPIX連動ETF（1306）の終値が、直近250営業日の終値の最高値から何%下にあるか。毎日の終値で判定する。</li>
<li><b>優良株</b> <span class="badge i">AIが決めた</span>：財務は見ていない。次の3つを全部満たす銘柄。①直近20営業日の平均売買代金（終値×出来高、前日まで）が<b>50億円以上</b>、②データが<b>750営業日以上</b>ある、③終値が<b>750営業日前（約3年前）より高い</b>。</li>
<li><b>大きく下げた</b>：その銘柄の終値が、直近250営業日の終値の最高値から<b>−25%以下</b>（高値の75%以下）。</li>
<li><b>買い方</b>：上の3つ（TOPIXが−15%以下・優良株・大きく下げた）がそろった日の終値で、1銘柄につき総資産の<b>10%</b>を買う。同じ日に何銘柄も当てはまったら、売買代金の大きい順。すでに持っている銘柄は買い増さない。</li>
<li><b>TOPIXの割合</b>：毎日の終値で、TOPIXを「総資産の100% − 個別株の時価」にそろえる（個別株が100%を超えたらTOPIXは0%）。</li>
<li><b>上限とお金</b>：個別株とTOPIXの合計は総資産の<b>130%</b>まで（買うときに確かめる）。100%を超えた分は信用で、金利は年2.8%を毎日かける。手数料0、配当なし。</li>
<li><b>売り</b>：TOPIXが高値から<b>−10%以内</b>（高値の90%以上）に戻った日の終値で、個別株を<b>全部</b>売る。−15%〜−10%の間は、持っている株はそのままで、新しくは買わない。銘柄ごとの利確・損切り・期限はない。</li>
</ul></details>
{tl_c("C2")}</div>
<div class="plan" style="--c:var(--s3)"><div class="pn">逆張り+30%売り</div><div class="pt">急落したら優良株の押し目を買い、銘柄ごとに利益が出たら売る</div>
<div class="pd">普段はTOPIXを100%。TOPIXが高値から−15%以上下げたら、大きく下げた優良株を買う。買値から+30%か、250営業日たったら、その銘柄を売ってTOPIXへ。</div>
<details class="more"><summary>詳しいルール</summary><ul>
<li><b>買う日</b>：TOPIXが高値から<b>−15%以下</b>の日だけ。</li>
<li><b>TOPIXの高値からの下げ</b>：TOPIX連動ETF（1306）の終値が、直近250営業日の終値の最高値から何%下にあるか。毎日の終値で判定する。</li>
<li><b>優良株</b> <span class="badge i">AIが決めた</span>：財務は見ていない。次の3つを全部満たす銘柄。①直近20営業日の平均売買代金（終値×出来高、前日まで）が<b>50億円以上</b>、②データが<b>750営業日以上</b>ある、③終値が<b>750営業日前（約3年前）より高い</b>。</li>
<li><b>大きく下げた</b>：その銘柄の終値が、直近250営業日の終値の最高値から<b>−25%以下</b>（高値の75%以下）。</li>
<li><b>買い方</b>：上の3つ（TOPIXが−15%以下・優良株・大きく下げた）がそろった日の終値で、1銘柄につき総資産の<b>10%</b>を買う。同じ日に何銘柄も当てはまったら、売買代金の大きい順。すでに持っている銘柄は買い増さない。</li>
<li><b>TOPIXの割合</b>：毎日の終値で、TOPIXを「総資産の100% − 個別株の時価」にそろえる（個別株が100%を超えたらTOPIXは0%）。</li>
<li><b>上限とお金</b>：個別株とTOPIXの合計は総資産の<b>130%</b>まで（買うときに確かめる）。100%を超えた分は信用で、金利は年2.8%を毎日かける。手数料0、配当なし。</li>
<li><b>売り</b>：銘柄ごとに、終値が買値の<b>+30%以上</b>になった日、または買ってから<b>250営業日</b>たった日の終値で全部売る。損切りはない。売ったお金はその日のうちにTOPIXへ。</li>
</ul></details>
{tl_c("C1")}</div>
<div class="plan" style="--c:var(--s2)"><div class="pn">A-1</div><div class="pt">上場来高値を更新した大型株を、少しずつ買い増して持ち続ける</div>
<div class="pd">上場来高値を更新した日に総資産の1%を買い、更新するたびに1%ずつ買い増す。TOPIXが200日線の下の日は買わない。売りは高値から−50%まで待つ。</div>
<details class="more"><summary>詳しいルール</summary><ul>
<li><b>上場来高値の更新</b>：その日のザラ場の高値が、前日までの高値の最高値を超えた日（本人の指定）。<span class="badge i">注意</span>使ったデータが2009年1月からなので、それより前に上場した銘柄は「2009年以降の最高値」で見ている。前日の終値より+50%以上の高値はデータの誤りとみなして除いた。</li>
<li><b>大型株</b> <span class="badge i">AIが足した</span>：直近20営業日の平均売買代金（終値×出来高、前日まで）が<b>50億円以上</b>で、データが<b>60営業日以上</b>ある銘柄。</li>
<li><b>買い方</b>：更新した日の終値で総資産の<b>1%</b>を買う。持っている銘柄が更新したら、また1%買い増す。同じ日に何銘柄もあれば、持っている銘柄を先に、その中では売買代金の大きい順。</li>
<li><b>上限</b>：合計は総資産の<b>130%</b>まで、1銘柄は<b>50%</b>まで（AIが足した）。100%を超えた分は信用で、金利は年2.8%。</li>
<li><b>相場が弱い日</b> <span class="badge i">AIが足した</span>：TOPIXの終値が200営業日の平均より下の日は、新しく買わない（持っている株はそのまま）。</li>
<li><b>売り</b> <span class="badge i">AIが変えた</span>：持っている間の終値の最高値から<b>−50%</b>を割った日に1/3を売り、次に割った日に残りの半分、3回目で全部売る。途中で高値を更新したら数え直す。本人の元のルール（抜けた水準を割ったら1/3ずつ）より、ずっと遅い。</li>
<li><b>TOPIXは持たない</b>：個別株を持っていないお金は現金のまま。</li>
</ul></details>
{tl_a()}</div>
<div class="plan" style="--c:var(--s4)"><div class="pn">D-1</div><div class="pt">業種ごと新高値をつけている、増益の大型株を買って120日で売る</div>
<div class="pd">時価総額1000億円以上の株が新高値をつけ、同じ業種の1/3超も新高値で、直近の通期が営業増益20%超なら10%買う。120営業日で売る。残りはTOPIX。詳しくは08。</div>
<details class="more"><summary>詳しいルール</summary><ul>
<li><b>新高値</b>：ザラ場の高値が、直前250営業日の最高値（52週高値）か、2000年以降の最高値（上場来高値）を超えた日。</li>
<li><b>大型株</b>：時価総額<b>1000億円以上</b>（株価×その期の株数。株数はIRBANKの総資産×自己資本比率÷BPSで逆算）、20日平均の売買代金1億円以上。</li>
<li><b>業種ごと新高値</b>：同じ33業種（20日平均売買代金1億円以上・データ250日以上の銘柄）のうち<b>1/3超</b>が直近20営業日に52週高値をつけている。</li>
<li><b>増益</b>：決算期末から60日たって分かっている直近の通期で、営業利益が前の期より<b>20%超</b>増えた（IRBANKの通期業績）。</li>
<li><b>買い方</b>：その日の終値で総資産の<b>10%</b>。同じ日に何銘柄もあれば売買代金の大きい順。持っている銘柄は買い増さない。個別株は合計100%まで、残りはTOPIX。</li>
<li><b>売り</b>：買ってから<b>120営業日</b>たった日の終値。損切りなし。</li>
<li><b>コスト</b>：<b>片道0.1%</b>（このページの他の戦略は手数料0）。信用は使わない。</li>
</ul></details></div>
</div>
<p class="small" style="margin-top:6px">pt＝戦略の騰落率（％）−TOPIXの騰落率（％）。詳しくは下の「※「+○pt」の読み方」を押すと開く。</p>
</header>

<div class="folds">
<details class="fold"><summary>※「+○pt」の読み方</summary>
<div class="rule"><ul>
<li><strong>pt（ポイント）は、騰落率の％どうしの引き算</strong>。戦略の騰落率（％）から、同じ期間のTOPIXの騰落率（％）を引いた差。</li>
<li><strong>例（逆張り微反発売りの2012年起点）</strong>：2012年1月の最初の営業日から2年間で、逆張り微反発売りは{ex_s*100:+.0f}%、同じ2年間のTOPIXは{ex_t*100:+.0f}%。差は {ex_s*100:.0f} − {ex_t*100:.0f} = <b>{(ex_s-ex_t)*100:+.0f}pt</b>。100万円で始めたなら、逆張り微反発売りは{(1+ex_s)*100:.0f}万円、TOPIXは{(1+ex_t)*100:.0f}万円になり、差の{(ex_s-ex_t)*100:.0f}万円が{(ex_s-ex_t)*100:.0f}ptにあたる（始めた金額に対する差）。</li>
<li><strong>「○％多い」とは別物</strong>：上の例で、逆張り微反発売りの最後の資産はTOPIXの{(1+ex_s)/(1+ex_t):.2f}倍、つまり<b>{((1+ex_s)/(1+ex_t)-1)*100:.0f}%多い</b>。{(ex_s-ex_t)*100:.0f}ptとは数字が違う。このページの「pt」はすべて引き算のほう。</li>
<li><strong>年率ではない</strong>：起点ごとの数字は<b>2年間まるごと</b>の騰落率の差。1年あたりではない。</li>
<li><strong>カードの「16起点の平均（対TOPIX）」</strong>：2010〜2025年の各年の初めから2年ずつ、16回分の「対TOPIX（pt）」を足して16で割ったもの。たとえば「+{s2[0]:.1f}pt」は、<b>2年持つと、TOPIXを持つより平均で始めた金額の{s2[0]:.1f}%ぶん多く増えた</b>という意味。</li>
<li><strong>「勝ち ○/16」</strong>は対TOPIXがプラスだった起点の数、<strong>「最悪」</strong>は16起点のうち一番負けた起点の対TOPIX（pt）。<strong>「最大の下落」</strong>は、その2年の途中で資産が一番高かった時から一番下がった割合（％）。</li>
<li><strong>A-1だけ測り始めが違う</strong>：A-1の表（04）は、株の比率が初めて70%以上になった日から2年後までを測り、TOPIXも同じ日からの騰落率で比べている（本人の指定）。</li>
</ul></div>
</details>
<details class="fold"><summary>※ 測り方（データ・起点・コスト）</summary>
<div class="rule"><ul>
<li><strong>データ</strong>：Yahooの日足（東証の約3,900銘柄、分割調整済み）。<b>上場廃止した銘柄は入っていない</b>（結果は良く出る方向にずれる）。配当は入れていない。</li>
<li><strong>起点</strong>：2010〜2025年の各年の最初の営業日から2年間（2025年起点は2026-12-22まで）。2010年代の10起点と2020年代の6起点の両方で勝つかを見た。</li>
<li><strong>コスト</strong>：売買手数料0、信用の買方金利は年2.8%を、総資産の100%を超えて持っている分にかける（本人の指示）。</li>
<li><strong>比べる相手</strong>：TOPIXは1306（ETF）の終値。「TOPIXを1.3倍で持つだけ」（金利込み）でも16起点の平均+2.2pt・9/16勝になるなので、これを大きく上回るかで判定した。</li>
<li><strong>約定</strong>：合図の出た日の終値で売買（B案は翌日の寄り）。</li>
</ul>
</div></details>
</div>

<section>
<h2><span class="n">00</span>2010年から通しで持った場合</h2>
<p class="lead">週末ごとの資産。最初は2010年1月=1。目盛りは対数。グラフにカーソルを当てると各時点の値が出る。<b>両端の縦のバー（金色）は左右に動かせる。</b>左のバーの位置を1倍（0%）として線を描き直し、右のバーの位置までの騰落率を、グラフの右端と下の表に出す。表は騰落率の高い順に並び、順位が変わると行が動いて入れ替わる。縦の目盛りも、2本のバーの間に合わせて変わるグラフのどこを押しても、近い方のバーがそこへ動く（キーボードでは、バーを選んで←→キー）。</p>
<div class="chart" id="chart"><div class="tip" id="tip"></div></div>
<div class="range" id="range"></div>
<div class="keys"><span><i style="background:var(--s1)"></i>逆張り微反発売り</span><span><i style="background:var(--s3)"></i>逆張り+30%売り</span><span><i style="background:var(--s2)"></i>A-1</span><span><i style="background:var(--s4)"></i>D-1</span><span><i style="background:#fff;height:6px"></i><b>TOPIX</b></span><span><i style="background:#ff3b30;height:6px"></i><b>日経平均</b></span></div>
<p class="small">年末の値：逆張り微反発売り {last["C2"]:.2f}倍、逆張り+30%売り {last["C1"]:.2f}倍、A-1 {last["A1"]:.2f}倍、D-1 {last["D1"]:.2f}倍、A-1を3割・逆張り+30%売りを7割 {last["B"]:.2f}倍、TOPIX {last["TOPIX"]:.2f}倍、日経平均 {last["N225"]:.2f}倍。</p>
</section>

<section>
<h2><span class="n">01</span>逆張り微反発売り：急落で個別株へ入れ替え、TOPIXが戻ったら全部TOPIXへ戻す</h2>
<blockquote class="req">本人の言葉（原文ママ）：「売りについて、買い値から 30% 上がるという条件を外し、250営業日経ったら売るという条件も外したいです」「新しい買いが入ってきたときに、古いものから順に売っていくっていうルールで、一旦試してみてほしい」</blockquote>
<div class="rule"><ul>
<li><strong>普段・買い</strong>：逆張り+30%売り（03）と同じ。普段はTOPIXを100%持ち、TOPIXが250日高値から<b>−15%以上</b>下げている日だけ、優良株の<b>−25%以上</b>の押しを総資産の10%ずつ買う。買った分だけTOPIXを減らし、合計は130%まで。</li>
<li><strong>売り</strong>：TOPIXが250日高値から<b>−10%以内に戻った日</b>に、個別株を<b>全部</b>終値で売ってTOPIXに戻す。<span class="badge i">AIが試した</span>戻りの基準は0%・−5%・−10%で、−10%が一番良かった（0%：平均+19.1pt、−5%：+19.3pt）。</li>
</ul></div>
{table('c2','c2_t','c2_mdd')}
<ul class="small">
<li>逆張り+30%売りとの差は16起点の平均で{d21:+.1f}pt。2010年からの通しは{(last["C2"]-1)*100:+.0f}%（逆張り+30%売り {(last["C1"]-1)*100:+.0f}%、TOPIX {(last["TOPIX"]-1)*100:+.0f}%）。</li>
<li>個別株を持つのは急落の最中だけで、持っていた日は全体の17%（平均の個別株の割合は22%）。逆張り+30%売りに大きく勝ったのは、下げが長かった起点（2012年+29pt、2019年+23pt、2018年+15pt）。2024年8月・2025年4月のようにすぐ戻った急落では、ほとんど持たないうちに全部売るので、2024年・2025年の起点は逆張り+30%売りに4〜7pt負けた。</li>
<li>本人の案「新しい買いが来たら古いものから順に売る」だけにすると、最初の急落で買った株を持ち続けてTOPIXに戻らず、通しは+135〜+355%に落ちた（全期間の88%の日でTOPIXが0%）。ほかに試した売り：銘柄が買った日の250日高値に戻ったら売る（平均+18.9pt、通し+496%）、買ってからTOPIXに20pt負けたら売る（+22.8pt、最悪−21pt、通し+614%）。</li>
</ul>
<h3>総資産に対するTOPIXと個別株の割合（毎日）</h3>
<div class="chart" id="wchart"><div class="tip" id="wtip"></div></div>
<div class="keys"><span><i style="background:var(--s1);height:10px;width:12px"></i>TOPIX</span><span><i style="background:var(--s2);height:10px;width:12px"></i>個別株</span><span><i style="background:var(--brass)"></i>下の段：TOPIXの250日高値からの下落率（点線が−15%で買い始め、−10%で全部売り）</span></div>
</section>

<section>
<h2><span class="n">02</span>レバレッジを150%・200%にした場合と、追証の確認</h2>
<blockquote class="req">本人の言葉（原文ママ）：「C1、C2 のレバー 150% とレバー 200% を作ってみてください。また、それに対して維持率の計算とか、お衣装になってないかっていうのも、できれば確認しといて。」（「お衣装」は追証のこと）</blockquote>
<div class="rule"><ul>
<li><strong>変えたところ</strong>：株とTOPIXの合計の上限を130%から<b>150%・200%</b>にした。普段のTOPIXは100%のままで、急落のときに個別株を上限まで買う。下の4行は、普段のTOPIXも150%・200%で持つ形。</li>
<li><strong>SBIの決まり</strong>（<a href="https://search.sbisec.co.jp/v2/popwin/info/stock/m_setsu.pdf" target="_blank" rel="noopener">信用取引の説明書</a>、原文）：「大引け後のお客様の委託保証金率が 20％を下回った場合には、20％を回復するまで追加保証金を差入れていただきます」。解消は「発生日の翌営業日まで」で、「2 営業日後の 12：00 までに」解消できないと全部の建玉を決済される。新規建ては予定の委託保証金率が31%を超える部分まで。</li>
<li><strong>委託保証金率の計算</strong> <span class="badge i">AIの判断で、実際より厳しめ</span>：全部を信用で建てたとみなし、（資産 − 銘柄ごとの含み益）÷ 建てた金額。SBIは評価損益を全部の建玉で合計して見るので、実際の率はこれより少し高い。毎日の終値で見ている（追証の判定も大引け）。</li>
</ul></div>
{levtable()}
<ul class="small">
<li><b>どの形でも、2010〜2026年に委託保証金率が20%を割った日（追証）はなかった。</b>一番低かったのはどれも2016年7月8日（英国のEU離脱の投票の直後）。上限200%なのに建てが256〜279%になっているのは、買った株が下げると資産が減って、持っている株の割合が上がるため。</li>
<li>その日からさらに全部が一律に下げると、逆張り微反発売り 200%は<b>あと約7%</b>、逆張り微反発売り 150%はあと約22%で追証にかかる（AIの概算）。データは2009年からなので、2008年のような下げは試せていない。</li>
<li>普段のTOPIXもレバをかける形は、勝ちの数も最悪の起点も悪くなった。急落のときだけレバを上げる方が良い。</li>
<li><span class="badge i">AIの見方</span>200%は数字は一番良いが、追証までの余裕が薄い。逆張り微反発売り 150%（太字）が、平均+28.4pt・15/16勝で、余裕も約22%あり、バランスが良い候補。</li>
</ul>
<h3>委託保証金率の推移（週ごとの最低、レバをかけていない日は100%として表示）</h3>
<div class="chart" id="mchart"><div class="tip" id="mtip"></div></div>
<div class="keys"><span><i style="background:var(--s1)"></i>逆張り微反発売り 150%</span><span><i style="background:var(--s2)"></i>逆張り微反発売り 200%</span><span><i style="background:var(--s3)"></i>逆張り+30%売り 200%</span><span><i style="background:var(--neg)"></i>20%（追証）</span><span><i style="background:var(--brass)"></i>31%（新規建ての下限）</span></div>
</section>

<section>
<h2><span class="n">03</span>逆張り+30%売り：TOPIXが急落したときだけ、優良株の押し目を買う</h2>
<blockquote class="req">本人の言葉（原文ママ）：「優良株の逆張りみたいな方針でC案の試行錯誤もして」</blockquote>
<div class="rule"><ul>
<li><strong>普段</strong>：TOPIXを100%持つ。</li>
<li><strong>買う日</strong>：TOPIXが250営業日の高値から<b>−15%以上</b>下げている日だけ。</li>
<li><strong>買う銘柄</strong>：優良株のうち、250営業日の高値から<b>−25%以上</b>下げた銘柄。その日の終値で総資産の10%ずつ買う。株とTOPIXの合計の上限は130%。</li>
<li><strong>売り</strong>：買値から<b>+30%</b>上がるか、<b>250営業日</b>たったら売る。</li>
<li><span class="badge i">AIが決めた</span>「優良株」は財務を見ず、<b>20日平均の売買代金が50億円以上で、株価が3年前より高い銘柄</b>で近似した。</li>
</ul></div>
{table('c','t','c_mdd')}
<ul class="small">
<li>2010年からの通し：{(last["C1"]-1)*100:+.0f}%（TOPIX {(last["TOPIX"]-1)*100:+.0f}%）。2010年代の10起点で平均+15.5pt（9/10勝）、2020年代の6起点で平均+22.6pt（6/6勝）。</li>
<li>前後の数字を変えた36通り（売買代金30〜100億円、TOPIX−15〜20%、銘柄−25〜30%、売り+20%/120日〜+30%/250日）は、<b>すべて平均してTOPIXに勝った</b>（+6.8〜+19.3pt）。</li>
<li>上限を100%にする（レバレッジなし）と平均+8.6pt・10/16勝に下がる。</li>
<li>買った時期は約10回の急落（2012年、2015〜16年、2018年末、2020年3月、2022年3月、2024年8月、2025年4月など）に集中しており、取引は通しで177回（勝率80%）と多くない。</li>
<li>個別株の押し目だけで買う形（25日線−8〜15%、高値−10〜30%、5日で−8〜12%、RSI25〜30）は、使わない資金を現金にしてもTOPIXで持っても、<b>すべてTOPIXに負けた</b>。効いているのは「市場全体が急落したとき」という条件。</li>
</ul>
</section>

<section>
<h2><span class="n">04</span>A-1：上場来高値の大型株を1%ずつ買い増す</h2>
<blockquote class="req">本人の元のルール（要約）：上場来高値を更新した日に1%買い、更新が続く限り毎日1%ずつ買い増す。直近の上場来高値の水準を割ったら1/3ずつ売る。レバレッジは130%まで。</blockquote>
<div class="rule"><ul>
<li><strong>買う銘柄</strong>：ザラ場の高値が上場来高値を超えた銘柄（本人の指定）。<span class="badge i">AIが足した</span>20日平均の売買代金50億円以上、上場から60営業日以上。</li>
<li><strong>買い方</strong>：その日の終値で総資産の1%を買い、更新した日ごとに1%ずつ買い増す。合計の上限130%、<span class="badge i">AIが足した</span>1銘柄の上限50%。</li>
<li><strong>相場が弱いとき</strong>：<span class="badge i">AIが足した</span>TOPIXが200日線の下にある日は買わない。</li>
<li><strong>売り</strong>：<span class="badge i">AIが変えた</span>保有中の最高値から−50%で1/3ずつ売る（実際にはほとんど売らない）。</li>
</ul></div>
{table('a','a_t','a_mdd')}
<ul class="small">
<li>測り始めは、株の比率が初めて70%以上になった日（本人の指定）。2010年からの通し：{(last["A1"]-1)*100:+.0f}%。</li>
<li>本人の元のルールそのまま（抜けた水準を割ったら3日で全部売る）では、<b>すべての起点で負けた</b>（平均−24pt）。たとえば2024年のフジクラは21回売り買いしてほとんど増えなかった。売りが早すぎて、大きく上がる銘柄を持ち続けられない。</li>
<li>上場来高値の条件を外すと平均+1.3ptまで落ちるので、高値で選ぶこと自体に効き目がある。一方、売りの幅（−45%〜一度も売らない）を変えても結果は変わらない。中身は「上場来高値にある大型株を約30銘柄持ち続ける」に近い。</li>
<li>弱点は下げ相場で、2010・2011・2018・2021年の起点では4〜33pt負けた。</li>
</ul>
</section>

<section>
<h2><span class="n">05</span>A-1と逆張り+30%売りを組み合わせる</h2>
<p class="lead">毎月、A-1を3割・逆張り+30%売りを7割に戻す形で、16起点の平均+{sb[0]:.1f}pt（{sb[1]}/16勝、最悪{sb[2]:+.0f}pt）。半々だと+16.0pt（13/16勝、最悪−19pt）、A-1を7割にすると+14.8pt（10/16勝）。A-1が負けた2018年・2021年の起点を逆張り+30%売りが補うが、逆張り+30%売りだけ（最悪−5pt）より安定はしない。</p>
{table('b','b_t','b_mdd')}
<p class="small">この表のA-1は起点の日から測っている（03・04の表とは測り始めが違う）。</p>
</section>

<section>
<h2><span class="n">06</span>小さいが安定して効いたもの（TOPIXの比率を上げ下げする形）</h2>
<div class="scroll"><table><thead><tr><th>ルール</th><th>16起点の平均（対TOPIX）</th><th>勝ち</th><th>最悪</th></tr></thead><tbody>
<tr><td>TOPIXが250日高値から−15%以上なら130%、25日線を上回ったら100%に戻す</td><td class="n pos">+4.2</td><td class="n">15/16</td><td class="n">−0.4</td></tr>
<tr><td>株メモ「暴落時のリバウンドが3日続いたらイケイケで買う」：TOPIXが−10%下げた後に3日続伸したら20日間130%</td><td class="n pos">+3.7</td><td class="n">13/16</td><td class="n"></td></tr>
</tbody></table></div>
<p class="small">どちらも逆張り+30%売りと同じく「市場全体が大きく下げたときに多く持つ」形。</p>
</section>

{d1_section(rows, D1, last, table, pct, pt, summary)}

<section>
<h2><span class="n">08</span>効かなかったもの</h2>
<ul>
<li><strong>B案（強い業種を持つ）</strong>：33業種の騰落率上位を月1回入れ替える形。2021〜25年の起点では勝ったが、2010〜19年の起点ではほぼ全形で負けた。200日線・100日線・120日騰落率で現金にする条件を足しても直らなかった。</li>
<li><strong>株メモ「ジワ下げのときは買わない」「全面安の日は逃げる」「方向感のないボラ相場はポジションを落とす」</strong>：TOPIXの比率の上げ下げとして試して−1.5〜+1.4pt。</li>
<li><strong>株メモ「好材料で下げ始めたら売り」</strong>：窓開けの始値割れで近似してA-1に足すと、良くならない（+15.3→+8〜15pt）。株探の開示（決算短信・業績修正・増配・自社株買い・分割）で判定する版は、2021〜25年の5起点では+8.7→+13.8ptに上がったが、2021年からの通しは+169%→+83%に下がり、評価は割れる。</li>
<li><strong>信用買い残がN週連続で増えたら売り</strong>（株探の銘柄ごとの週次の買い残、2021年4月以降の696銘柄）：A-1に足すと5起点の平均は+11〜+26ptに上がるが、2021年からの通しは+101〜+223%（A-1は+169%）とNによってばらつく。銘柄ごとに見ると、連続で増えた後の株価はむしろやや強く、一部の大きな値上がりが平均を引き上げていた。逆張り+30%売りから除外すると+23.8→+18.8〜24.2pt。</li>
<li><strong>信用買い残がN週連続で減ったら売り</strong>：A-1が良くならない。逆張り+30%売りが買う急落時には連続で減っている銘柄が1件もなかった。</li>
</ul>
</section>

<footer>
集計：Claude（2026-12-23）。株価：Yahoo Finance 日足、開示・信用残：株探。スクリプトはリポジトリの <code>kensho_backtest/</code>（fetch.py → load.py で株価の表を作り、bt.py がA案、btb.py がB案、bc.py がC案の売買を計算。build_page.py がこのページを作る）。自動更新なし。過去のデータへの当てはめなので、同じ結果が今後も出るとは限らない。
</footer>
</div>
<script>
const C={json.dumps(cur)};
const WD={json.dumps(D['c2w'])};
const LM={json.dumps(D['levm'])};
(function(){{
  // 左のバーの位置を1倍（0%）として線を描き直し、右のバーの位置で何倍かを出す
  const box=document.getElementById('chart'), tip=document.getElementById('tip'), rg=document.getElementById('range');
  const W=900,H=380,L=52,R=118,T=12,Bm=28;
  const n=C.d.length, keys=[['C2','var(--s1)','逆張り微反発売り',''],['C1','var(--s3)','逆張り+30%売り',''],['A1','var(--s2)','A-1',''],['D1','var(--s4)','D-1',''],['TOPIX','#ffffff','TOPIX',''],['N225','#ff3b30','日経平均','']], big=k=>k[0]==='TOPIX'||k[0]==='N225';
  const x=i=>L+(W-L-R)*i/(n-1);
  let ia=0, ib=n-1, drag=null, y=null, base={{}}, raf=0;
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="資産の推移（左のバーの位置を1倍として表示）"><g class="grid ax" id="gy"></g><g class="grid ax">`;
  let py=null; C.d.forEach((d,i)=>{{const yr=d.slice(0,4); if(yr!==py&&(+yr)%2===0){{s+=`<text x="${{x(i)}}" y="${{H-8}}" text-anchor="middle">${{yr}}</text>`}} py=yr}});
  s+=`</g><defs><clipPath id="plotclip"><rect x="${{L}}" y="${{T}}" width="${{W-L-R}}" height="${{H-T-Bm}}"/></clipPath></defs><g id="lines" clip-path="url(#plotclip)"></g><g id="labs"></g>`;
  s+=`<rect id="shL" y="${{T}}" height="${{H-T-Bm}}" fill="var(--bg)" opacity=".6" pointer-events="none"/><rect id="shR" y="${{T}}" height="${{H-T-Bm}}" fill="var(--bg)" opacity=".6" pointer-events="none"/>`;
  s+=`<line id="cx" y1="${{T}}" y2="${{H-Bm}}" stroke="var(--ink-3)" stroke-width="1" visibility="hidden"/><rect x="${{L}}" y="${{T}}" width="${{W-L-R}}" height="${{H-T-Bm}}" fill="transparent" id="hit"/>`;
  ['a','b'].forEach(k=>{{s+=`<g class="hd" id="hd_${{k}}" tabindex="0" role="slider" aria-label="${{k==='a'?'期間の始め（ここを1倍にする）':'期間の終わり'}}"><rect x="-14" y="${{T}}" width="28" height="${{H-T-Bm}}" fill="transparent"/><line y1="${{T}}" y2="${{H-Bm}}" stroke="var(--brass)" stroke-width="2"/><rect class="knob" x="-7" y="${{T+(H-T-Bm)/2-16}}" width="14" height="32" rx="4" fill="var(--brass)" stroke="var(--surface)" stroke-width="2"/><text y="${{H-Bm+14}}" text-anchor="middle" style="fill:var(--brass);font-size:10.5px;font-family:'IBM Plex Mono',monospace;font-weight:600"></text></g>`}});
  s+='</svg>';
  box.insertAdjacentHTML('afterbegin',s);
  const svg=box.querySelector('svg'), cx=svg.querySelector('#cx');
  const idxAt=ev=>{{const r=svg.getBoundingClientRect(); const px=(ev.clientX-r.left)*W/r.width; return Math.max(0,Math.min(n-1,Math.round((px-L)/(W-L-R)*(n-1))))}};
  const yrs=(i,j)=>(Date.parse(C.d[j])-Date.parse(C.d[i]))/(365.25*864e5);
  const v=(k,i)=>C[k][i]/base[k];
  function drawLines(){{
    keys.forEach(k=>base[k[0]]=C[k[0]][ia]);
    let mx=1,mn=1; keys.forEach(k=>{{for(let i=ia;i<=ib;i++){{const q=v(k[0],i); if(q>mx)mx=q; if(q<mn)mn=q}}}});
    const lmin=Math.log(mn/1.08), lmax=Math.log(mx*1.08);
    y=q=>T+(H-T-Bm)*(1-(Math.log(Math.max(q,1e-6))-lmin)/(lmax-lmin));
    // 目盛り：範囲に合わせて 1倍を中心に
    const cand=[0.25,0.33,0.5,0.67,0.8,0.9,1,1.25,1.5,2,3,4,6,8,12,16,24,32]; let tk=cand.filter(q=>Math.log(q)>=lmin&&Math.log(q)<=lmax);
    if(tk.length>7) tk=tk.filter(q=>[0.25,0.5,1,2,4,8,16,32].includes(q));
    svg.querySelector('#gy').innerHTML=tk.map(q=>`<line x1="${{L}}" x2="${{W-R}}" y1="${{y(q)}}" y2="${{y(q)}}" ${{q===1?'style="stroke:var(--ink-3);stroke-dasharray:2 3"':''}}/><text x="${{L-8}}" y="${{y(q)+4}}" text-anchor="end">${{q}}倍</text>`).join('');
    let h=''; [...keys.filter(k=>!big(k)),...keys.filter(big)].forEach(k=>{{let p='';for(let i=0;i<n;i++){{p+=(i?'L':'M')+x(i).toFixed(1)+' '+Math.max(-50,Math.min(H+50,y(v(k[0],i)))).toFixed(1)}}
      h+=(big(k)?`<path d="${{p}}" fill="none" stroke="var(--bg)" stroke-width="9" stroke-linejoin="round"/>`:'')+`<path d="${{p}}" fill="none" stroke="${{k[1]}}" stroke-width="${{big(k)?5:1.4}}" stroke-linejoin="round" opacity="${{big(k)?1:.6}}"/>`}});
    svg.querySelector('#lines').innerHTML=h;
    const ends=keys.map(k=>[k,y(v(k[0],ib))]).sort((a,b)=>a[1]-b[1]); for(let i=1;i<ends.length;i++) if(ends[i][1]-ends[i-1][1]<14) ends[i][1]=ends[i-1][1]+14;
    svg.querySelector('#labs').innerHTML=ends.map(([k,yy])=>`<text class="lab" x="${{W-R+6}}" y="${{yy+4}}" ${{big(k)?`style="fill:${{k[1]}};font-size:14px;font-weight:700"`:''}}>${{k[2]}} ${{((v(k[0],ib)-1)*100>=0?'+':'')+((v(k[0],ib)-1)*100).toFixed(0)}}%</text>`).join('');
  }}
  function paint(){{
    drawLines();
    [['a',ia],['b',ib]].forEach(([k,i])=>{{const g=svg.querySelector('#hd_'+k); g.setAttribute('transform',`translate(${{x(i)}},0)`); g.querySelector('text').textContent=C.d[i].slice(0,7).replace('-','/'); g.setAttribute('aria-valuetext',C.d[i])}});
    const sl=svg.querySelector('#shL'), sr=svg.querySelector('#shR');
    sl.setAttribute('x',L); sl.setAttribute('width',Math.max(0,x(ia)-L)); sr.setAttribute('x',x(ib)); sr.setAttribute('width',Math.max(0,W-R-x(ib)));
    const yy=yrs(ia,ib), t=C.TOPIX[ib]/C.TOPIX[ia];
    if(!rg.dataset.built){{
      let h=`<div class="rh"><span id="rgTxt"></span><button type="button" id="rgAll">全期間に戻す</button></div>`;
      h+='<p class="small" style="margin:4px 0 6px">騰落率の高い順に並ぶ。バーを動かして順位が変わると、行が動いて入れ替わる。「TOPIXとの差」は、この期間の騰落率（％）からTOPIXの騰落率（％）を引いたもの（年率ではない）。</p>';
      h+='<div class="rk"><div class="rkh"><span>順位</span><span>戦略</span><span>騰落率</span><span>年率</span><span>TOPIXとの差（pt）</span></div><div class="rkb" style="height:'+(keys.length*34)+'px">';
      keys.forEach(k=>{{h+=`<div class="rkr" data-k="${{k[0]}}"><span class="rkn"></span><span><i style="background:${{k[1]}}"></i>${{k[2]}}</span><span class="n rr"></span><span class="n ra"></span><span class="n rd"></span></div>`}});
      rg.innerHTML=h+'</div></div>'; rg.dataset.built=1;
      rg.querySelector('#rgAll').onclick=()=>{{ia=0;ib=n-1;paint()}};
    }}
    rg.querySelector('#rgTxt').innerHTML=`左のバー <b>${{C.d[ia]}}</b> を0%として、右のバー <b>${{C.d[ib]}}</b> までの騰落率（${{yy.toFixed(1)}}年）`;
    const res=keys.map(k=>{{const m=C[k[0]][ib]/C[k[0]][ia]; return {{k:k[0], r:(m-1)*100, ann:yy>0.05?(Math.pow(m,1/yy)-1)*100:NaN, dif:(m-t)*100}}}}).sort((p,q)=>q.r-p.r);
    res.forEach((o,rank)=>{{const row=rg.querySelector(`.rkr[data-k="${{o.k}}"]`);
      row.style.transform=`translateY(${{rank*34}}px)`;
      row.querySelector('.rkn').textContent=(rank+1)+'位';
      row.querySelector('.rr').textContent=(o.r>=0?'+':'')+o.r.toFixed(0)+'%';
      row.querySelector('.ra').textContent=isNaN(o.ann)?'—':(o.ann>=0?'+':'')+o.ann.toFixed(1)+'%';
      const d=row.querySelector('.rd'); d.textContent=o.k==='TOPIX'?'—':(o.dif>=0?'+':'')+o.dif.toFixed(0);
      d.className='n rd '+(o.k==='TOPIX'?'':(o.dif>0.5?'pos':o.dif<-0.5?'neg':''));
    }});
  }}
  const later=()=>{{if(!raf) raf=requestAnimationFrame(()=>{{raf=0;paint()}})}};
  ['a','b'].forEach(k=>{{const g=svg.querySelector('#hd_'+k);
    g.addEventListener('pointerdown',ev=>{{drag=k; g.setPointerCapture(ev.pointerId); ev.preventDefault(); tip.style.display='none'; cx.setAttribute('visibility','hidden')}});
    g.addEventListener('pointermove',ev=>{{if(drag!==k)return; const i=idxAt(ev); if(k==='a') ia=Math.min(i,ib-1); else ib=Math.max(i,ia+1); later()}});
    g.addEventListener('pointerup',()=>{{drag=null}}); g.addEventListener('pointercancel',()=>{{drag=null}});
    g.addEventListener('keydown',ev=>{{const st=ev.shiftKey?52:4; let d=ev.key==='ArrowLeft'?-st:ev.key==='ArrowRight'?st:0; if(!d)return; ev.preventDefault();
      if(k==='a') ia=Math.max(0,Math.min(ia+d,ib-1)); else ib=Math.min(n-1,Math.max(ib+d,ia+1)); paint()}});
  }});
  const hit=svg.querySelector('#hit');
  // グラフのどこを押しても、近い方のバーがそこへ来て、そのまま動かせる（スマホでつかみやすく）
  hit.addEventListener('pointerdown',ev=>{{const i=idxAt(ev); drag=Math.abs(i-ia)<=Math.abs(i-ib)?'a':'b';
    hit.setPointerCapture(ev.pointerId); ev.preventDefault(); tip.style.display='none'; cx.setAttribute('visibility','hidden');
    if(drag==='a') ia=Math.min(i,ib-1); else ib=Math.max(i,ia+1); later()}});
  hit.addEventListener('pointerup',()=>{{drag=null}}); hit.addEventListener('pointercancel',()=>{{drag=null}});
  hit.addEventListener('pointermove',ev=>{{if(drag){{const i=idxAt(ev); if(drag==='a') ia=Math.min(i,ib-1); else ib=Math.max(i,ia+1); later(); return}} const i=idxAt(ev);
    cx.setAttribute('x1',x(i)); cx.setAttribute('x2',x(i)); cx.setAttribute('visibility','visible');
    tip.innerHTML='<b>'+C.d[i]+'</b>（'+C.d[ia]+'＝1倍）<br>'+keys.map(k=>`<i style="background:${{k[1]}}"></i>${{k[2]}} ${{v(k[0],i).toFixed(2)}}倍`).join('<br>');
    tip.style.display='block'; const bx=box.getBoundingClientRect(); let lx=ev.clientX-bx.left+14; if(lx>bx.width-190) lx-=210; tip.style.left=lx+'px'; tip.style.top='18px';}});
  hit.addEventListener('pointerleave',()=>{{tip.style.display='none';cx.setAttribute('visibility','hidden')}});
  paint();
}})();
(function(){{
  const box=document.getElementById('mchart'), tip=document.getElementById('mtip'), D=LM, n=D.d.length;
  const W=900,L=48,R=14,H=280,T=10,B=24, x=i=>L+(W-L-R)*i/(n-1), y=v=>T+(H-T-B)*(1-v/1.0);
  const K=[['C2_150','var(--s1)','逆張り微反発売り 150%'],['C2_200','var(--s2)','逆張り微反発売り 200%'],['C1_200','var(--s3)','逆張り+30%売り 200%']];
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="委託保証金率の推移"><g class="grid ax">`;
  [0,0.2,0.31,0.5,1].forEach(v=>{{const st=v===0.2?'style="stroke:var(--neg);stroke-dasharray:4 3"':v===0.31?'style="stroke:var(--brass);stroke-dasharray:4 3"':'';s+=`<line x1="${{L}}" x2="${{W-R}}" y1="${{y(v)}}" y2="${{y(v)}}" ${{st}}/><text x="${{L-6}}" y="${{y(v)+4}}" text-anchor="end">${{Math.round(v*100)}}%</text>`}});
  let py=null; D.d.forEach((d,i)=>{{const yr=d.slice(0,4); if(yr!==py){{if(+yr%2===0)s+=`<text x="${{x(i)}}" y="${{H-6}}" text-anchor="middle">${{yr}}</text>`; py=yr}}}});
  s+='</g>';
  K.slice().reverse().forEach(k=>{{s+=`<path d="M${{D[k[0]].map((v,i)=>x(i).toFixed(1)+' '+y(v).toFixed(1)).join('L')}}" fill="none" stroke="${{k[1]}}" stroke-width="1.6"/>`}});
  s+=`<line id="mcx" y1="${{T}}" y2="${{H-B}}" stroke="var(--ink-3)" visibility="hidden"/><rect x="${{L}}" y="${{T}}" width="${{W-L-R}}" height="${{H-T-B}}" fill="transparent"/></svg>`;
  box.insertAdjacentHTML('afterbegin',s);
  const svg=box.querySelector('svg'), cx=svg.querySelector('#mcx');
  svg.addEventListener('pointermove',e=>{{const r=svg.getBoundingClientRect(); let i=Math.round(((e.clientX-r.left)*W/r.width-L)/(W-L-R)*(n-1)); i=Math.max(0,Math.min(n-1,i));
    cx.setAttribute('x1',x(i)); cx.setAttribute('x2',x(i)); cx.setAttribute('visibility','visible');
    tip.innerHTML=`<b>${{D.d[i]}}の週</b><br>`+K.map(k=>`<i style="background:${{k[1]}}"></i>${{k[2]}} ${{D[k[0]][i]>=0.999?'レバなし':(D[k[0]][i]*100).toFixed(0)+'%'}}`).join('<br>');
    tip.style.display='block'; const b=box.getBoundingClientRect(); let lx=e.clientX-b.left+14; if(lx>b.width-170) lx-=190; tip.style.left=lx+'px'; tip.style.top='14px'}});
  svg.addEventListener('pointerleave',()=>{{tip.style.display='none'; cx.setAttribute('visibility','hidden')}});
}})();
(function(){{
  const box=document.getElementById('wchart'), tip=document.getElementById('wtip'), D=WD, n=D.d.length;
  const W=900,L=48,R=14,H=420,T1=10,H1=260,G=24,H2=96,B=24;
  const x=i=>L+(W-L-R)*i/(n-1), y1=v=>T1+H1*(1-v/1.4), y2=v=>T1+H1+G+H2*(-v/0.30);
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="逆張り微反発売りのTOPIXと個別株の割合"><g class="grid ax">`;
  [0,0.5,1,1.3].forEach(v=>{{s+=`<line x1="${{L}}" x2="${{W-R}}" y1="${{y1(v)}}" y2="${{y1(v)}}"/><text x="${{L-6}}" y="${{y1(v)+4}}" text-anchor="end">${{Math.round(v*100)}}%</text>`}});
  [0,-0.10,-0.15,-0.3].forEach(v=>{{s+=`<line x1="${{L}}" x2="${{W-R}}" y1="${{y2(v)}}" y2="${{y2(v)}}" ${{(v===-0.15||v===-0.10)?'stroke-dasharray="4 4" style="stroke:var(--brass);opacity:.6"':''}}/><text x="${{L-6}}" y="${{y2(v)+4}}" text-anchor="end">${{Math.round(v*100)}}%</text>`}});
  let py=null; D.d.forEach((d,i)=>{{const yr=d.slice(0,4); if(yr!==py){{if(+yr%2===0)s+=`<text x="${{x(i)}}" y="${{H-6}}" text-anchor="middle">${{yr}}</text>`; py=yr}}}});
  s+='</g>';
  const top=D.topix.map((v,i)=>v+D.stock[i]);
  const area=(lo,hi)=>'M'+hi.map((v,i)=>x(i).toFixed(1)+' '+y1(v).toFixed(1)).join('L')+'L'+lo.map((v,i)=>x(n-1-i).toFixed(1)+' '+y1(lo[n-1-i]).toFixed(1)).join('L')+'Z';
  s+=`<path d="${{area(D.topix.map(()=>0),D.topix)}}" fill="var(--s1)" opacity=".85"/><path d="${{area(D.topix,top)}}" fill="var(--s2)" opacity=".9"/>`;
  s+=`<path d="M${{D.dd.map((v,i)=>x(i).toFixed(1)+' '+y2(v==null?0:Math.max(v,-0.3)).toFixed(1)).join('L')}}" fill="none" stroke="var(--brass)" stroke-width="1.5"/>`;
  s+=`<line id="wcx" y1="${{T1}}" y2="${{H-B}}" stroke="var(--ink-3)" visibility="hidden"/><rect x="${{L}}" y="${{T1}}" width="${{W-L-R}}" height="${{H-T1-B}}" fill="transparent"/></svg>`;
  box.insertAdjacentHTML('afterbegin',s);
  const svg=box.querySelector('svg'), cx=svg.querySelector('#wcx');
  svg.addEventListener('pointermove',e=>{{const r=svg.getBoundingClientRect(); let i=Math.round(((e.clientX-r.left)*W/r.width-L)/(W-L-R)*(n-1)); i=Math.max(0,Math.min(n-1,i));
    cx.setAttribute('x1',x(i)); cx.setAttribute('x2',x(i)); cx.setAttribute('visibility','visible');
    tip.innerHTML=`<b>${{D.d[i]}}</b><br><i style="background:var(--s1)"></i>TOPIX ${{(D.topix[i]*100).toFixed(0)}}%<br><i style="background:var(--s2)"></i>個別株 ${{(D.stock[i]*100).toFixed(0)}}%<br><i style="background:var(--brass)"></i>TOPIXの高値から ${{D.dd[i]==null?'—':(D.dd[i]*100).toFixed(1)+'%'}}`;
    tip.style.display='block'; const b=box.getBoundingClientRect(); let lx=e.clientX-b.left+14; if(lx>b.width-170) lx-=190; tip.style.left=lx+'px'; tip.style.top='14px'}});
  svg.addEventListener('pointerleave',()=>{{tip.style.display='none'; cx.setAttribute('visibility','hidden')}});
}})();
</script>
</body>
</html>'''
open(B.parent/'docs'/'kensho_backtest.html','w',encoding='utf-8').write(html)
print('ok', len(html))
