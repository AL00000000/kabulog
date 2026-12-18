"""results.json から docs/kensho_stoploss.html を作る。
使い方: python kensho_stoploss/build_page.py
持ち続けより成績がよかったセルを、持ち続けとの比の水準で4段階の金色に光らせる。
"""
import re
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(ROOT, 'kensho_zouhai', 'style.css'), encoding='utf-8').read()
GM = lambda v: float(np.exp(np.mean(np.log(v))))

GOLD_CSS = '''
/* ---- 持ち続けとの比で塗り分け ---- */
td.g1{color:#f2d38b;background:rgba(255,209,102,.07)}
td.g2{color:#ffd166;background:rgba(255,209,102,.15);box-shadow:inset 0 0 0 1px rgba(255,209,102,.35);text-shadow:0 0 6px rgba(255,209,102,.45);font-weight:600}
td.g3{color:#ffe7a3;background:linear-gradient(135deg,rgba(255,190,50,.34),rgba(255,226,140,.16));box-shadow:inset 0 0 0 1px rgba(255,209,102,.7),0 0 14px rgba(255,190,60,.35);text-shadow:0 0 9px rgba(255,209,102,.8);font-weight:700}
td.g4{color:#1d1400;background:linear-gradient(110deg,#a8780a 0%,#ffd166 28%,#fff6d0 44%,#ffd166 60%,#a8780a 100%);background-size:260% 100%;animation:shine 3.4s linear infinite;box-shadow:0 0 18px rgba(255,200,70,.75),inset 0 0 0 1px #fff2b8;font-weight:700;text-shadow:none}
td.g4 .sub{color:#3a2a00}
@keyframes shine{from{background-position:100% 0}to{background-position:-160% 0}}
@media (prefers-reduced-motion:reduce){td.g4{animation:none;background-position:40% 0}}
td.g0{color:var(--ink)}
td.l1{color:var(--ink-2)}
td.l2{color:var(--ink-3)}
td.l3{color:#8a5d6a;background:rgba(255,91,106,.05)}
td.base{color:var(--slate);font-weight:600}
.sub{color:var(--ink-3);font-size:11.5px;font-weight:400}
.legend{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 6px;font-size:12px}
.lg{display:inline-flex;align-items:center;gap:6px;color:var(--ink-2)}
.lg b{display:inline-block;min-width:64px;text-align:center;padding:3px 8px;border-radius:2px;font-family:"IBM Plex Mono",monospace;font-size:12px}
details.fold{margin:10px 0;border:1px solid var(--line);border-radius:6px;padding:0 14px}details.fold>summary{cursor:pointer;padding:12px 0;font-weight:700;color:var(--ink)}details.fold>summary .n{margin-right:8px}details.fold[open]>summary{border-bottom:1px solid var(--line);margin-bottom:8px}
blockquote.req{margin:10px 0;padding:10px 16px;border-left:3px solid var(--teal);background:var(--surface);color:var(--ink);font-size:14px}
.tr{font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--ink-2)}
tr.sep td{border-top:2px solid var(--line)}
td.trd{text-align:left;white-space:normal;min-width:300px}
/* ---- 表：左端の列を固定し、横スクロールできることを影で示す ---- */
.scroll{position:relative;-webkit-overflow-scrolling:touch;
  background:linear-gradient(90deg,var(--surface) 30%,transparent) left/24px 100% no-repeat local,
             linear-gradient(270deg,var(--surface) 30%,transparent) right/24px 100% no-repeat local,
             radial-gradient(farthest-side at 100% 50%,rgba(0,0,0,.55),transparent) right/12px 100% no-repeat scroll,
             var(--surface)}
.scroll td:first-child,.scroll th:first-child{position:sticky;left:0;z-index:1;background:var(--surface);box-shadow:1px 0 0 var(--line)}
.scroll th:first-child{background:var(--surface-2);z-index:2}
.scroll tr.hl td:first-child{background:var(--band)}
.scroll tr.sep td[colspan]{position:static;box-shadow:none}
details.fold>summary{list-style:none;display:flex;align-items:baseline;gap:8px}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::after{content:"＋";margin-left:auto;color:var(--brass);font-family:"IBM Plex Mono",monospace;font-weight:600}
details.fold[open]>summary::after{content:"−"}
/* ---- スマホ ---- */
@media (max-width:620px){
  body{font-size:14.5px;line-height:1.8}
  .wrap{padding:0 14px 40px}
  header.top{padding:14px 0 18px;margin-bottom:24px}
  .eyebrow{font-size:10.5px;letter-spacing:.08em;margin-bottom:10px}
  h1{font-size:24px}
  p.sub{font-size:13.5px;line-height:1.75;margin-top:12px}
  .cards{grid-template-columns:1fr 1fr;gap:8px;margin:20px 0 6px}
  .card{padding:12px 12px 10px}
  .card .lbl{font-size:11px;min-height:0;line-height:1.5}
  .card .big{font-size:23px;margin-top:6px}
  .card .big span{font-size:14px!important}
  .card .foot{font-size:10.5px;line-height:1.5}
  .legend{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px;margin:14px 0 4px;font-size:11px}
  .lg b{min-width:0;width:74px;flex:none;padding:2px 4px;font-size:10.5px}
  section{margin-top:36px}
  h2{font-size:18px;padding-bottom:8px}
  h3{font-size:15px;margin:22px 0 8px}
  li{font-size:13.5px}
  .small{font-size:12.5px}
  blockquote.req{padding:8px 12px;font-size:13.5px}
  details.fold{padding:0 12px}
  details.fold>summary{padding:12px 0;font-size:14.5px;line-height:1.5}
  .scroll{margin:12px -14px;border-left:0;border-right:0;border-radius:0}
  table{font-size:12.5px}
  th,td{padding:7px 8px}
  th{font-size:10.5px;letter-spacing:0;white-space:normal;min-width:4.8em;vertical-align:bottom}
  td:first-child,th:first-child{min-width:7.5em;max-width:10.5em;font-size:12px;line-height:1.5}
  th{min-width:5.5em}
  span.sub{font-size:10.5px}
  td.trd{min-width:240px;font-size:11px}
  .tr{font-size:11px}
  .cv{padding:12px 14px}
  .cv h4{font-size:14px;line-height:1.55}
  .cv p{font-size:13px}
  footer{font-size:11.5px;margin-top:44px}
}
'''


def tier(r):
    if r is None or (isinstance(r, float) and math.isnan(r)): return ''
    if r >= 2.5: return 'g4'
    if r >= 1.5: return 'g3'
    if r >= 1.1: return 'g2'
    if r >= 1.005: return 'g1'
    if r > 0.995: return 'g0'
    if r >= 0.9: return 'l1'
    if r >= 0.7: return 'l2'
    return 'l3'


def f2(v): return f'{v:.2f}'
def pc(v, s=False): return f'{v*100:+.0f}%' if s else f'{v*100:.0f}%'


def cell(x, base, fmt=f2, sub=''):
    r = x / base
    return f'<td class="n {tier(r)}" title="持ち続け比 {r:.2f}倍">{fmt(x)}{sub}</td>'


def rcell(r, sub=''):
    return f'<td class="n {tier(r)}">{r:.2f}{sub}</td>'


def table(head, rows):
    return f'<div class="scroll"><table><thead><tr>{"".join(head)}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def th(*xs): return [f'<th>{x}</th>' for x in xs]
def jd(s): return s[2:].replace('-', '/') if s else '—'
def sub(s): return f'<br><span class="sub">{s}</span>'


def trades_html(tr):
    out = [f'{jd(i)} {o:,.0f} → {jd(j) if j else "保有中"}{f" {x:,.0f}" if x else ""}' for i, o, j, x in tr]
    return '<span class="tr">' + '　｜　'.join(out) + '</span>' if out else '<span class="tr">売買なし</span>'


LEGEND = '''<div class="legend">
<span class="lg"><b style="color:#1d1400;background:linear-gradient(110deg,#a8780a,#ffd166 30%,#fff6d0 45%,#ffd166 60%,#a8780a);box-shadow:0 0 12px rgba(255,200,70,.7)">2.5倍〜</b>輝金</span>
<span class="lg"><b style="color:#ffe7a3;background:rgba(255,190,50,.34);box-shadow:inset 0 0 0 1px rgba(255,209,102,.7),0 0 10px rgba(255,190,60,.35)">1.5〜2.5</b>濃金</span>
<span class="lg"><b style="color:#ffd166;background:rgba(255,209,102,.15);box-shadow:inset 0 0 0 1px rgba(255,209,102,.35)">1.1〜1.5</b>金</span>
<span class="lg"><b style="color:#f2d38b;background:rgba(255,209,102,.07)">1.005〜1.1</b>淡金</span>
<span class="lg"><b style="color:var(--ink);border:1px solid var(--line)">±0.5%</b>引き分け</span>
<span class="lg"><b style="color:var(--ink-3);border:1px solid var(--line)">〜0.995</b>負け（負けが大きいほど暗い）</span>
</div>
<p class="small">倍率は「同じ期間を持ち続けた場合」と比べた比。セルにカーソルを置くと比が出ます。</p>'''

R3, R3S = R['r3'], R['r3s']
VS = R['volrs']
kh = R['kx_hold']; km = R['kx_meta']
KR = R['kx_rules']

# ---------------------------------------------------------------- キオクシア
rows = [f'<tr class="hl"><td>持ち続け</td><td class="n base">{f2(kh["x"])}</td><td class="n">{pc(kh["dd"])}</td><td class="n">1</td>'
        f'<td class="n base">{f2(kh["tax"])}</td><td class="n base">{f2(kh["peak"])}</td></tr>']
for r in KR[:3]:
    rows.append(f'<tr><td>{r["name"]}で売り、20日高値更新で再in</td>{cell(r["x"], kh["x"])}<td class="n">{pc(r["dd"])}</td>'
                f'<td class="n">{r["n"]}</td>{cell(r["tax"], kh["tax"])}{cell(r["peak"], kh["peak"])}</tr>')
kx_table = table(th('ルール', '現在の資産倍率', '最大下落', '買い回数', '税引き後（概算）', '天井6/22時点'), rows)
kx_tr = ''.join(f'<li><b>{r["name"]}</b>：{trades_html(r["trades"])}</li>' for r in KR[:3])
shift_rows = [f'<tr><td>{jd(s["d"])}に買った場合</td><td class="n base">{f2(s["hold"])}</td>' + ''.join(cell(x, s['hold']) for x in s['r']) + '</tr>'
              for s in R['kx_shift']]
shift_table = table(th('買った日', '持ち続け') + [f'<th>{x}で売り</th>' for x in R3S], shift_rows)

# ---------------------------------------------------------------- 選抜12銘柄
sel_rows = []
for s in R['sel_rows']:
    tds = ''.join(cell(x, s['hold'], sub=sub(f'{pc(dd)}・{n}回')) for x, dd, n in s['r'])
    sel_rows.append(f'<tr{" class=hl" if s["c"] in ("285A", "4062") else ""}><td>{s["name"]}（{s["c"]}）</td><td class="n">{pc(s["ytd"], True)}</td>'
                    f'<td class="n">{jd(s["start"])}</td><td class="n base">{f2(s["hold"])}{sub(pc(s["hdd"]))}</td>{tds}</tr>')
sel_table = table(th('銘柄', '年初来', '買った日', '持ち続け') + [f'<th>{x}で売り</th>' for x in R3S], sel_rows)
P_ = R['pool']
prow = []
for key, lab in (('sel', f'選抜{P_["sel"]["n"]}銘柄'), ('selx', '選抜（キオクシア除く）'), ('wide', f'母集団{P_["wide"]["n"]}銘柄')):
    prow.append(f'<tr><td>{lab}</td>' + ''.join(rcell(v, sub(f'勝ち{w}・下落{d*100:+.0f}pt')) for v, w, d in P_[key]['r']) + '</tr>')
pool_table = table(th('対象（持ち続け比の幾何平均）') + [f'<th>{x}で売り</th>' for x in R3S], prow)
ib_tr = ''.join(f'<li><b>{k}で売り</b>：{trades_html(v)}</li>' for k, v in R['ibiden_trades'].items())

# ---------------------------------------------------------------- 6/23から
J = R['jun']


def jun_table(c, nm):
    h = J[c]['hold']
    rows = [f'<tr class="hl"><td>持ち続け</td><td class="n base">{f2(h[0])}（{pc(h[0]-1, True)}）</td><td class="n">{pc(h[1])}</td><td class="n base">{f2(h[0])}</td><td></td></tr>']
    for i, lab in enumerate(R3):
        b, f = J[c]['buy'][i], J[c]['flat'][i]
        rows.append(f'<tr><td>{lab}で売り</td>{cell(b["x"], h[0], sub=f" （{pc(b["x"]-1, True)}）")}<td class="n">{pc(b["dd"])}</td>'
                    f'{cell(f["x"], h[0])}<td class="trd">{trades_html(b["trades"])}</td></tr>')
    return f'<h3>{nm}（6/23の寄り {J[c]["px"]:,.0f}円）</h3>' + table(th('ルール', '6/23に買った場合', '最大下落', '6/23は買わず、20日高値更新の合図で買った場合', '売買（6/23に買った場合）'), rows)


jp_rows = [f'<tr><td>{p["lab"]}・{"6/23に買う" if p["mode"]=="buy" else "買わずに合図を待つ"}</td><td class="n base">{f2(p["hold"])}</td>'
           + ''.join(cell(x, p['hold'], sub=sub(f'勝ち{w}／{p["n"]}')) for x, w in p['r']) + '</tr>' for p in R['jun_pool']]
jun_pool = table(th('対象（幾何平均）', '持ち続け') + [f'<th>{x}で売り</th>' for x in R3S], jp_rows)

# ---------------------------------------------------------------- 過去の相場


def hist_table(idx):
    rows = []
    for h in R['hist']:
        for k, p in enumerate(h['pts']):
            lab = (f'<b>{h["name"]}</b>（{h["c"]}）<br><span class="sub">買い {jd(h["start"])}（{h["start_px"]:,.0f}円）→ 天井 {jd(h["peak"])}（{h["peak_px"]:,.0f}円）・σ {h["sig"]*100:.1f}%</span>'
                   if k == 0 else '')
            rows.append(f'<tr{" class=sep" if k == 0 else ""}><td>{lab}</td><td class="n">{p["lab"]}{sub(jd(p["d"]))}</td>'
                        f'<td class="n base">{f2(p["hold"][0])}{sub(pc(p["hold"][1]))}</td>'
                        + ''.join(cell(p['r'][i][0], p['hold'][0], sub=sub(f'{pc(p["r"][i][1])}・{p["r"][i][2]}回')) for i in idx) + '</tr>')
    return table(th('銘柄', '時点', '持ち続け') + [f'<th>{VS[i]}で売り</th>' for i in idx], rows)




def spike_table():
    rows = []
    for h in R['spike']:
        for k, p in enumerate(h['pts']):
            lab = (f'<b>{h["name"]}</b>（{h["c"]}）<br><span class="sub">買い {jd(h["start"])}（{h["start_px"]:,.0f}円）→ 天井 {jd(h["peak"])}（{h["peak_px"]:,.0f}円）→ 現在 {h["last_px"]:,.0f}円</span>'
                   if k == 0 else '')
            rows.append(f'<tr{" class=sep" if k == 0 else ""}><td>{lab}</td><td class="n">{p["lab"]}{sub(jd(p["d"]))}</td>'
                        f'<td class="n base">{f2(p["hold"][0])}{sub(pc(p["hold"][1]))}</td>'
                        + ''.join(cell(p['r'][i][0], p['hold'][0], sub=sub(f'{pc(p["r"][i][1])}・{p["r"][i][2]}回')) for i in range(3)) + '</tr>')
    pool = []
    for k, lab in enumerate(('天井', '現在')):
        rr = [np.array([h['pts'][k]['r'][i][0] / h['pts'][k]['hold'][0] for h in R['spike']]) for i in range(3)]
        pool.append(f'<tr><td>{lab}の時点</td>' + ''.join(rcell(GM(v), sub(f'勝ち{int((v >= 1.005).sum())}／{len(v)}')) for v in rr) + '</tr>')
    return (table(th('銘柄', '時点', '持ち続け', '高値から15%下落で売り', '高値から25%下落で売り', '高値から40%下落で売り'), rows)
            + f'<h3>{len(R["spike"])}銘柄をまとめると（持ち続け比の幾何平均）</h3>'
            + table(th('時点', '15%で売り', '25%で売り', '40%で売り'), pool))


def spike_trades():
    out = []
    for h in R['spike']:
        t = '、'.join(f'{jd(a)} {b:,.0f}円→' + (f'{jd(c)} {d:,.0f}円' if c else '保有中') for a, b, c, d in h['tr15'])
        out.append(f'<li><b>{h["name"]}</b>：{t}</li>')
    return '<ul class="small">' + ''.join(out) + '</ul>'


# ---------------------------------------------------------------- 半導体全般
def cyc_peak(c):
    rows_ = c['rows']; up = np.array([r['up'] for r in rows_]); days = np.array([r['days'] for r in rows_])
    M = np.array([r['rp'][:3] for r in rows_])
    rows = []
    for i, lab in enumerate(R3):
        v = M[:, i]
        rows.append(f'<tr><td>{lab}で売り</td>{rcell(GM(v))}{rcell(float(np.median(v)))}'
                    f'<td class="n">{int((v >= 1.005).sum())}</td><td class="n">{int(((v > 0.995) & (v < 1.005)).sum())}</td>'
                    f'{rcell(float(v.max()))}{rcell(float(v.min()))}</tr>')
    q = np.quantile(up, [1/3, 2/3]); bands = [up <= q[0], (up > q[0]) & (up <= q[1]), up > q[1]]
    trows = [f'<tr><td>上昇幅{lab}（{int(m.sum())}銘柄・中央値{np.median(up[m]):.2f}倍・{np.median(days[m]):.0f}日）</td>'
             + ''.join(rcell(GM(M[m, i])) for i in range(3)) + '</tr>' for lab, m in zip(('小', '中', '大'), bands)]
    return (f'<h3>{c["lab"]}：{len(rows_)}銘柄、天井までの持ち続けは中央値{np.median(up):.2f}倍（{np.median(days):.0f}営業日）</h3>'
            + table(th('ルール', '持ち続け比（幾何平均）', '中央値', '勝ち', '引き分け', '最良', '最悪'), rows)
            + table(th('天井までの上昇幅') + [f'<th>{x}で売り</th>' for x in R3S], trows))


def cyc_vol(c):
    rows_ = c['rows']; rows = []
    for i, s in enumerate(VS):
        w = [r['w'][i] for r in rows_ if r['w'][i]]
        wtxt = f'{np.median(w)*100:.0f}%' if w and VS[i][0] != 'A' else '日々変動'
        if i in (3, 6): rows.append('<tr class="sep"><td colspan="6"></td></tr>')
        rows.append(f'<tr><td>{s}で売り</td><td class="n">{wtxt}</td>{rcell(GM([r["rp"][i] for r in rows_]))}'
                    f'{rcell(GM([r["rz"][i] for r in rows_]))}<td class="n">{sum(r["rz"][i] >= 1.005 for r in rows_)}／{len(rows_)}</td>'
                    f'<td class="n">{np.mean([r["ddi"][i] for r in rows_])*100:+.0f}pt</td></tr>')
    return (f'<h3>{c["lab"]}：{len(rows_)}銘柄（σの中央値 {np.median([r["sig"] for r in rows_])*100:.1f}%）</h3>'
            + table(th('ルール', '下落幅の中央値', '天井時点（持ち続け比）', f'{c["endlab"]}（持ち続け比）', f'{c["endlab"]}で勝ち', '最大下落の改善'), rows))


def vol_tercile(c):
    rows_ = c['rows']; sg = np.array([r['sig'] for r in rows_]); q = np.quantile(sg, [1/3, 2/3])
    bands = [sg <= q[0], (sg > q[0]) & (sg <= q[1]), sg > q[1]]
    out = []
    for lab, m in zip(('低い', '中くらい', '高い'), bands):
        rr = [r for r, k in zip(rows_, m) if k]
        out.append(f'<tr><td>ボラティリティが{lab}（{len(rr)}銘柄・σ中央値{np.median(sg[m])*100:.1f}%）</td>'
                   + ''.join(rcell(GM([r['rz'][i] for r in rr])) for i in (0, 3, 1, 4))
                   + ''.join(rcell(GM([r['rp'][i] for r in rr])) for i in (0, 3)) + '</tr>')
    return table(th('', f'15%（{c["endlab"]}）', f'σ×4（{c["endlab"]}）', f'25%（{c["endlab"]}）', f'σ×7（{c["endlab"]}）', '15%（天井）', 'σ×4（天井）'), out)





c0 = R['cyc'][0]['rows']
post_pre = [np.median([r['sig_post'] / r['sig'] for r in c['rows']]) for c in R['cyc']]
krows = [f'<tr class="hl"><td>持ち続け</td><td class="n">—</td><td class="n base">{f2(kh["x"])}</td><td class="n">{pc(kh["dd"])}</td><td class="n base">{f2(kh["peak"])}</td></tr>']
for i, r in enumerate(KR):
    if i in (3, 6): krows.append('<tr class="sep"><td colspan="5"></td></tr>')
    krows.append(f'<tr><td>{r["name"]}</td><td class="n">{(pc(r["w"]) if r["w"] else "日々変動")}</td>{cell(r["x"], kh["x"])}<td class="n">{pc(r["dd"])}</td>{cell(r["peak"], kh["peak"])}</tr>')
kx_vol = table(th('売りルール（再inは20日高値）', '実際の下落幅', '現在', '最大下落', '天井6/22時点'), krows)
best = KR[0]
t15_geo = GM([r['rp'][0] for r in c0])

html = f'''<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>損切り・再inルールは持ち続けに勝てるか</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{CSS}{GOLD_CSS}</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <div class="eyebrow">仮説検証等 ／ バックテスト ／ 2026-12-17 ／ 自動更新なし</div>
  <h1>損切り・再inルールは、持ち続けに勝てるか<br><span style="font-size:.6em">キオクシアと半導体株、過去の大相場で</span></h1>
  <p class="sub">「買ってからの高値から○%下がったら売り、20日高値を更新したら買い直す」だけのルールで、持ち続けるより成績がよくなるか。下落幅は15%・25%・40%の3つに絞り、2025年9月に新高値を抜けたキオクシアから、半導体株・過去の大相場まで試しました。あわせて「下落幅を銘柄のボラティリティに比例させればもっと良くなる」という仮説も検証。<b>キオクシアでは結果論でルールが持ち続けの2.7倍になったが、天井の時点ではどのルールも負けていて、勝てたのは天井後の暴落を避けたから。ボラティリティ比例は成績を改善しなかった。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--slate)"><div class="lbl">キオクシア<br>持ち続け（25/9/11→現在）</div><div class="big">{kh["x"]:.1f}倍</div><div class="foot">最大下落 {pc(kh["dd"])}</div></div>
    <div class="card" style="--c:var(--brass)"><div class="lbl">同・高値から15%下落で売り<br>20日高値更新で再in</div><div class="big">{best["x"]:.1f}倍</div><div class="foot">最大下落 {pc(best["dd"])}・買い{best["n"]}回</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">同じ2つを天井（6/22）で比べると<br>持ち続け → 15%ルール</div><div class="big">{kh["peak"]:.1f}<span style="font-size:18px">→{best["peak"]:.1f}</span></div><div class="foot">天井の時点では持ち続けの勝ち</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">半導体{len(c0)}銘柄の天井時点<br>15%ルールの持ち続け比</div><div class="big">{t15_geo:.2f}</div><div class="foot">幾何平均・今回の上昇局面</div></div>
  </div>
  {LEGEND}
</header>

<section>
  <h2><span class="n">01</span>問い</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-17、同じ会話で順に</p>
  <blockquote class="req">去年の9月ごろの当時の新高値抜けた頃から今日までのキオクシアについて、少なくとも結果論としてでいいから、値動きのみの損切りルールと、再inルールを考えて、単に現物で持ち続けるよりも成績のよかったルールが作れそうか考えて</blockquote>
  <blockquote class="req">年初来騰落率が高い半導体系の中から銘柄を抜き出して、それらも合わせて調べて。また、イビデンも。</blockquote>
  <blockquote class="req">同じルールを6月23日から現在までで適用した場合は、どうなる？</blockquote>
  <blockquote class="req">同じルールを2021年の新高値天井つけるまでの、M3 とか2022年の船系とか23年の三菱重工とか24年の藤倉のチャートで試してみて。</blockquote>
  <blockquote class="req">半導体系全般についても、持ち続けと損切りルールの中で、天井の時点での成績比較について調べて。</blockquote>
  <blockquote class="req">元々のボラティリティに比例して損切りルールを決めれば、さらに成績が良くなるんじゃないかと仮定した。</blockquote>
  <p class="small">2つ目の問いには「イラン戦争については例外として、値動き以外のルールを作ってもいい」が続いていた。開戦・停戦・戦闘再開の3つの日付だけで例外を作って検証したが、合意する・しないの報道のたびの上げ下げを拾えておらず解像度が浅いため、本人の指示で掲載を取り下げた（2026-12-17）。</p>
  <p class="lead"><b>答え：</b>キオクシア1銘柄に後から合わせれば、持ち続けを大きく上回るルールは作れる。ただし他の半導体株・過去の大相場では上回らず、天井の時点で比べると持ち続けがほぼ全勝。損切りルールは「上昇の一部を払って、天井後の暴落の多くを避ける保険」として働き、利益を上乗せする手段にはなっていない。下落幅をボラティリティに比例させても、同じ幅の固定％より良くはならなかった。</p>
</section>

<section>
  <h2><span class="n">02</span>ルールと約定の決まり</h2>
  <ul>
    <li><b>売り</b>：買ってからの最高終値から <b>15%・25%・40%</b> 下落した終値で売る（03節ではボラティリティ比例版も）</li>
    <li><b>再in</b>：終値が直近20営業日の終値の最高値を超えたら買い直す</li>
    <li>判定は終値、約定は<b>翌営業日の始値</b>（07節だけは合図の日の終値）。寄らずのストップ安・高（高値＝安値）の日は約定できず翌日以降に持ち越す。売買コストは片道0.1%。</li>
    <li>税は原則無視。キオクシアだけ特定口座（源泉あり）の概算を併記。</li>
    <li>株価はYahoo Finance日足（分割調整済み）。最終日 {R["asof"]} は<b>前場引け時点</b>の値。過去の大相場（07）は配当込みの調整後株価で計算し、売っている間は配当を受け取らない扱い。</li>
  </ul>
  <p class="small"><span class="badge i">AIの解釈</span>「新高値抜け」はキオクシアについては2025年3月の上場来高値（分割調整後で高値{km["prev_high"]:,.0f}円）を終値で抜けた25/09/10（終値{km["signal_close"]:,.0f}円）とし、翌日 {jd(km["start"])} の寄り {km["start_px"]:,.0f}円で買ったとした。他の銘柄は「52週高値（06・07節は過去3年の高値）を終値で初めて抜けた翌日の寄り」で機械的に決めた。</p>
</section>

<section>
  <h2><span class="n">03</span>仮説：下落幅をボラティリティに比例させると良くなるか</h2>
  <p class="small"><span class="badge m">原文ママ</span>「元々のボラティリティに比例して損切りルールを決めれば、さらに成績が良くなるんじゃないかと仮定した。」</p>
  <p class="small"><span class="badge i">AIの解釈</span>「元々のボラティリティ」を<b>買う前日までの60営業日の日次リターンの標準偏差（σ）</b>とし、売りを「高値からσのk倍下落」にした（買い直すたびにσを測り直す）。比較のため、毎日変わる値幅で決める「高値からATR（20日の平均的な1日の値幅）のk倍下落」も試した。k は下落幅の中央値が固定の15%・25%・40%に近くなるよう 4・7・10（σ）、3・5・8（ATR）にした。再inはどれも20日高値。</p>
  <p class="lead"><b>結果：改善しなかった。</b>同じくらいの下落幅で比べると、σ比例は固定％と同等か悪い。ATR比例も固定％とほぼ同じ。理由は2つ見つかった。</p>
  <ul>
    <li><b>ボラティリティが高い銘柄ほど、天井後の下げも大きい。</b>固定15%はボラティリティの高い銘柄で最も成績が良く、σ比例にするとまさにその銘柄で下落幅を広げてしまう（下の表）。</li>
    <li><b>新高値を抜けると値動きが荒くなる。</b>買ったあとの60日のσは、買う前の60日の中央値{post_pre[0]:.2f}倍（今回）・{post_pre[1]:.2f}倍（前回）。買う前のσは「元々の」値動きを測れても、その後の値動きは測れていない。</li>
  </ul>
  <h3>半導体株（売買代金10億円以上）でまとめると</h3>
  {''.join(cyc_vol(c) for c in R['cyc'])}
  <p class="small">「天井時点」はその銘柄の最高終値の日、「現在／2024年末」は期末までの成績。いずれも持ち続け比の幾何平均。「勝ち」は持ち続けを0.5%以上上回った銘柄数。最大下落の改善はプラスほど下落が浅くなった。</p>
  <h3>ボラティリティの高低で分けると（今回の局面）</h3>
  {vol_tercile(R['cyc'][0])}
  <h3>キオクシアでは</h3>
  {kx_vol}
  <p class="small">キオクシアの買う前のσは{R["kx_sig"]*100:.1f}%で、σ×4で下落幅は平均{pc(KR[3]["w"])}、σ×10で{pc(KR[5]["w"])}（買い直すたびに測り直した平均）。キオクシアのように元々荒い銘柄ほど幅が広がり、6月の暴落で降りるのが遅れた。</p>
  <h3>過去の大相場では</h3>
  {hist_table(range(3, 9))}
  <p class="small">フジクラはATR×3が持ち続けを上回ったが、同じATR×3が三菱重工では持ち続けの3割弱。銘柄ごとに当たり外れが大きく、一貫した改善ではない。</p>
</section>

<section>
  <h2><span class="n">04</span>年初来上位の半導体12銘柄とイビデン</h2>
  <p class="lead">売買代金が1日100億円以上の半導体関連から、年初来騰落率の上位12銘柄を機械的に選んだ（イビデンは6位で含まれる）。キオクシアほどの差は出ず、銘柄ごとに勝ち負けが分かれる。</p>
  {sel_table}
  <p class="small">下段は最大下落と買い回数。買いは各銘柄が2025年9月以降に52週高値を初めて抜けた翌日の寄り。</p>
  <h3>イビデンの売買</h3>
  <ul>{ib_tr}</ul>
  <h3>銘柄をまとめると</h3>
  <p class="lead">年初来で選んでいない母集団{P_["wide"]["n"]}銘柄（売買代金10億円以上）では、3つのルールとも持ち続けを下回る。最大下落は浅くなる。</p>
  {pool_table}
  <p class="small">下段は持ち続けを0.5%以上上回った銘柄数と、最大下落の平均の改善幅（プラスほど浅くなった）。</p>
</section>

<section>
  <h2><span class="n">05</span>天井翌日（6/23）から当てはめると</h2>
  <p class="lead">下落局面だけを切り出したので、ルールが勝つのは当然に近い。利益が出たルールはなく、「損を小さくした」だけ。</p>
  {jun_table("285A", "キオクシア")}
  {jun_table("4062", "イビデン")}
  <h3>銘柄をまとめると</h3>
  {jun_pool}
</section>

<section>
  <h2><span class="n">06</span>過去の大相場：海運・三菱重工・フジクラ・5大商社</h2>
  <p class="lead">天井の時点では、川崎汽船の25%ルールを除いて持ち続けが上か同じ。現在まで含めると10銘柄すべてで持ち続けが上回る（持ち続け比の幾何平均は15%が0.58、25%が0.77、40%が0.84）。5大商社は2020年のバフェット氏の買いから5年以上、押しても高値を取り戻し続けたので、15%ルールは振り落とされては高く買い直すことを6〜8回繰り返した。フジクラは天井から−69%（配当込み）下げても持ち続けが上だった。エムスリーは天井後に戻らなかったので、07節の一過性大相場銘柄に移した。</p>
  {hist_table(range(0, 3))}
  <p class="small">配当込みの調整後株価で計算。買いは過去3年の高値を終値で初めて抜けた翌日の寄り。海運の「天井」は2021〜22年の最高値。商社は2020/9以降に3年高値を抜けた日を起点にした（伊藤忠は2020/9/1の時点で抜けていた）。天井が2026年の銘柄は「天井1年後」を省略。価格は分割調整後。<br><span class="badge i">AIの解釈</span>海運や三菱重工は2〜3年かけて上がり、その間に何度も振り落とされて高く買い直した。キオクシアは1年弱の一直線の上昇で売買が3回だけだった。</p>
</section>

<section>
  <h2><span class="n">07</span>一過性大相場銘柄：エムスリー・木徳神糧・さくらインターネット・テラドローン・アストロスケール・ユニチカ・メタプラネット</h2>
  <p class="lead">テーマで短期間に数倍になり、その後に大きく崩れた銘柄。天井の時点では持ち続けが上か同じ銘柄が多いが、現在まで含めると15%ルールは7銘柄すべてで持ち続けを上回った（持ち続け比の幾何平均1.47倍。エムスリーは0.71倍対0.71倍でほぼ引き分け）。上昇相場が続いた半導体や海運とは逆の結果。</p>
  {spike_table()}
  <p class="small">売り・買い直しとも合図の出た日の終値で約定（最初の買いだけ翌日の寄り）。配当込みの調整後株価で計算し、表の価格は分割調整後。買いは過去3年（上場3年未満は上場来）の高値を終値で初めて抜けた翌日。テラドローンは2025年3月の上場直後の高値ではなく、2026年の大相場で前の高値を抜けた日を起点にした。メタプラネットの天井は2024〜25年の最高値。</p>
  <h3>15%ルールの売買</h3>
  {spike_trades()}
  <p class="small"><span class="badge i">AIの解釈</span>天井から戻らない銘柄では、天井後に一度売ってしまえば、その後の買い直しで多少負けても持ち続けの下落より小さく済む。ただしエムスリーのように5年かけて下げると、途中の戻りで買い直しては切られる損が積み重なり、差はほぼなくなる。また、メタプラネットの25%ルール（持ち続け比13.6倍）は、2025年2〜4月の急落で売って安く買い直せた一度の巡り合わせが大きく、再現性は低い。どの銘柄が「一過性」かは天井の後でしか分からない。</p>
</section>

<section>
  <h2><span class="n">08</span>半導体株全般：天井の時点での比較</h2>
  <p class="lead">売買代金10億円以上の半導体関連で、52週高値を抜けた翌日に買い、その銘柄の天井の日で比べた。持ち続けは天井の日に資産が最大になるので、ルールが勝つには売値より安く買い直す必要があり、上昇相場ではほぼ起きない。<b>15%ルールは天井までの成果の1〜2割、大きく上げた銘柄では2〜3割を取り損ねる。</b>40%は天井までに売らなかった銘柄が多く、ほぼ引き分け。</p>
  {''.join(cyc_peak(c) for c in R['cyc'])}
  <p class="small">「勝ち」は持ち続けを0.5%以上上回ったもの、「引き分け」は±0.5%以内（多くは一度も売らなかった銘柄）。前回は2023年中に52週高値を抜けた銘柄を2024年末までの天井で見た。</p>
</section>

<section>
  <h2><span class="n">09</span>まとめ</h2>
  <div class="caveats">
    <div class="cv"><h4>海運や商社など、上がり続けている株では、損切りルールよりも持ち続けることが正義</h4><p>海運3社・三菱重工・フジクラ・5大商社の10銘柄は、現在まで含めてどのルールも持ち続けを下回った（持ち続け比の幾何平均は15%が0.58、25%が0.77、40%が0.84）。押しても高値を取り戻すので、売るたびに高く買い直すことになる。</p></div>
    <div class="cv"><h4>メタプラネットやエムスリーなど、戻らないタイプの大相場では、損切りルールが特に重要</h4><p>一過性大相場の7銘柄では、15%ルールが7銘柄すべてで持ち続けを上回った（持ち続け比の幾何平均1.47倍）。天井から−70〜−94%下げて戻らないので、一度降りれば大きな下落を避けられる。</p></div>
  </div>
</section>

<footer>
  集計：Claude（2026-12-17）。株価：Yahoo Finance 日足。スクリプトはリポジトリの <code>kensho_stoploss/</code>（fetch.py → analyze.py → build_page.py。engine.py が売買の本体、results.json が計算結果、universe.json が半導体の母集団）。投資判断の推奨ではありません。
</footer>
</div>
</body>
</html>
'''
def fold(html):
    """結論だけ表に出し、02〜08節は「詳細」の折りたたみにしまう(本人の指示 2026-12-17)"""
    secs = re.findall(r'<section>\n  <h2><span class="n">(\d\d)</span>(.*?)</h2>\n(.*?)</section>\n', html, re.S)
    if not secs:
        return html
    start = html.index('<section>')
    end = html.index('</section>\n', html.index('<span class="n">09</span>')) + len('</section>\n')
    by = {n: (t, b) for n, t, b in secs}
    t1, b1 = by['01']
    lead = re.search(r'  <p class="lead">.*?</p>\n', b1, re.S).group(0)
    q1 = b1.replace(lead, '')
    out = ('<section>\n  <h2><span class="n">01</span>' + t1 + '</h2>\n' + lead
           + '  <details class="fold"><summary>問いの原文と経緯</summary>\n' + q1 + '  </details>\n</section>\n\n')
    t10, b10 = by['09']
    out += '<section>\n  <h2><span class="n">09</span>' + t10 + '</h2>\n' + b10 + '</section>\n\n'
    out += '<section>\n  <h2>詳細</h2>\n  <p class="small">押すと開きます。</p>\n'
    for n, t, b in secs:
        if n in ('01', '09'):
            continue
        out += f'  <details class="fold"><summary><span class="n">{n}</span>{t}</summary>\n{b}  </details>\n'
    out += '</section>\n'
    return html[:start] + out + html[end:]


html = fold(html)
open(os.path.join(ROOT, 'docs', 'kensho_stoploss.html'), 'w', encoding='utf-8').write(html)
print('written', len(html))
