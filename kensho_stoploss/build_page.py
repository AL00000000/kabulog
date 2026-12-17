"""results.json から docs/kensho_stoploss.html を作る。
使い方: python kensho_stoploss/build_page.py
持ち続けより成績がよかったセルを、持ち続けとの比の水準で4段階の金色に光らせる。
"""
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(ROOT, 'kensho_zouhai', 'style.css'), encoding='utf-8').read()

GOLD_CSS = '''
/* ---- 持ち続けとの比で塗り分け ---- */
td.g1{color:#f2d38b;background:rgba(255,209,102,.07)}
td.g2{color:#ffd166;background:rgba(255,209,102,.15);box-shadow:inset 0 0 0 1px rgba(255,209,102,.35);text-shadow:0 0 6px rgba(255,209,102,.45);font-weight:600}
td.g3{color:#ffe7a3;background:linear-gradient(135deg,rgba(255,190,50,.34),rgba(255,226,140,.16));box-shadow:inset 0 0 0 1px rgba(255,209,102,.7),0 0 14px rgba(255,190,60,.35);text-shadow:0 0 9px rgba(255,209,102,.8);font-weight:700}
td.g4{color:#1d1400;background:linear-gradient(110deg,#a8780a 0%,#ffd166 28%,#fff6d0 44%,#ffd166 60%,#a8780a 100%);background-size:260% 100%;animation:shine 3.4s linear infinite;box-shadow:0 0 18px rgba(255,200,70,.75),inset 0 0 0 1px #fff2b8;font-weight:700;text-shadow:none}
@keyframes shine{from{background-position:100% 0}to{background-position:-160% 0}}
@media (prefers-reduced-motion:reduce){td.g4{animation:none;background-position:40% 0}}
td.g0{color:var(--ink)}
td.l1{color:var(--ink-2)}
td.l2{color:var(--ink-3)}
td.l3{color:#8a5d6a;background:rgba(255,91,106,.05)}
td.base{color:var(--slate);font-weight:600}
td.sub{color:var(--ink-3);font-size:11.5px}
.legend{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 6px;font-size:12px}
.legend table{width:auto}
.lg{display:inline-flex;align-items:center;gap:6px;color:var(--ink-2)}
.lg b{display:inline-block;min-width:64px;text-align:center;padding:3px 8px;border-radius:2px;font-family:"IBM Plex Mono",monospace;font-size:12px}
.hm table{font-size:11.5px}
.hm th,.hm td{padding:5px 6px}
.hm td:first-child,.hm th:first-child{min-width:92px}
.hm th.v{writing-mode:vertical-rl;text-orientation:mixed;white-space:nowrap;padding:8px 4px;vertical-align:bottom;text-align:left}
blockquote.req{margin:10px 0;padding:10px 16px;border-left:3px solid var(--teal);background:var(--surface);color:var(--ink);font-size:14px}
.tr{font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--ink-2)}
.tag{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
td.tie{color:var(--ink-2)}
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


def rcell(r, fmt=None):
    """持ち続け比そのものを表示するセル"""
    return f'<td class="n {tier(r)}">{(fmt or f2)(r)}</td>'


def table(head, rows):
    return f'<div class="scroll"><table><thead><tr>{"".join(head)}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def th(*xs): return [f'<th>{x}</th>' for x in xs]


def jd(s): return s[2:].replace('-', '/') if s else '—'


def trades_html(tr):
    out = []
    for i, o, j, x in tr:
        out.append(f'{jd(i)} {o:,.0f} → {jd(j) if j else "保有中"}{f" {x:,.0f}" if x else ""}')
    return '<span class="tr">' + '　｜　'.join(out) + '</span>'


LEGEND = '''<div class="legend">
<span class="lg"><b class="g4" style="color:#1d1400;background:linear-gradient(110deg,#a8780a,#ffd166 30%,#fff6d0 45%,#ffd166 60%,#a8780a);box-shadow:0 0 12px rgba(255,200,70,.7)">2.5倍〜</b>輝金</span>
<span class="lg"><b style="color:#ffe7a3;background:rgba(255,190,50,.34);box-shadow:inset 0 0 0 1px rgba(255,209,102,.7),0 0 10px rgba(255,190,60,.35)">1.5〜2.5</b>濃金</span>
<span class="lg"><b style="color:#ffd166;background:rgba(255,209,102,.15);box-shadow:inset 0 0 0 1px rgba(255,209,102,.35)">1.1〜1.5</b>金</span>
<span class="lg"><b style="color:#f2d38b;background:rgba(255,209,102,.07)">1.005〜1.1</b>淡金</span>
<span class="lg"><b style="color:var(--ink);border:1px solid var(--line)">±0.5%</b>引き分け</span>
<span class="lg"><b style="color:var(--ink-3);border:1px solid var(--line)">〜0.995</b>負け（負けが大きいほど暗い）</span>
</div>
<p class="small">倍率は「同じ期間を持ち続けた場合」と比べた比。セルにカーソルを置くと比が出ます。</p>'''

# ---------------------------------------------------------------- 01 キオクシア
kh = R['kx_hold']; km = R['kx_meta']
best = R['kx_rules'][0]
rows = [f'<tr class="hl"><td>持ち続け</td><td class="n base">{f2(kh["x"])}</td><td class="n">{pc(kh["dd"])}</td><td class="n">1</td>'
        f'<td class="n base">{f2(kh["tax"])}</td><td class="n base">{f2(kh["peak"])}</td></tr>']
for r in R['kx_rules']:
    rows.append(f'<tr><td>{r["ex"]}で売り、{r["re"]}で再in</td>{cell(r["x"], kh["x"])}<td class="n">{pc(r["dd"])}</td>'
                f'<td class="n">{r["n"]}</td>{cell(r["tax"], kh["tax"])}{cell(r["peak"], kh["peak"])}</tr>')
kx_table = table(th('ルール', '現在の資産倍率', '最大下落', '買い回数', '税引き後（概算）', '天井6/22時点'), rows)

G = R['kx_grid']


def heat(key, base):
    head = '<th>売り＼再in</th>' + ''.join(f'<th class="v" title="{l}">{s}</th>' for s, l in zip(G['re'], G['rel']))
    body = []
    for i, (s, l) in enumerate(zip(G['ex'], G['exl'])):
        tds = ''.join(f'<td class="n {tier(v/base)}" title="{l}で売り／{G["rel"][j]}で再in：{v:.2f}倍（持ち続け比{v/base:.2f}）">{v:.1f}</td>'
                      for j, v in enumerate(G[key][i]))
        body.append(f'<tr><td title="{l}">{s}</td>{tds}</tr>')
    return f'<div class="scroll hm"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


cuts_rows = []
for c in R['kx_cuts']:
    t = c['top'][0]
    cuts_rows.append(f'<tr><td>{jd(c["cut"])}で前後に分ける</td><td class="n">{c["beatA"]}／441</td><td class="n">{c["beatB"]}／441</td>'
                     f'<td class="n">{c["corr"]:+.2f}</td><td class="l" style="text-align:left">{t["rule"]}</td>'
                     f'{cell(t["A"], c["hA"])}{cell(t["B"], c["hB"])}</tr>')
cuts_table = table(th('分け方', '前半で持ち続けに勝った数', '後半で勝った数', '前後の順位相関', '前半1位のルール', '前半の成績', '後半の成績'), cuts_rows)

st = R['kx_sens_trail']
sens1 = table(['<th>売りの下落幅</th>'] + [f'<th>{v}%</th>' for v, _ in st],
              ['<tr><td>資産倍率（再in：20日高値）</td>' + ''.join(cell(x, kh['x'], lambda v: f'{v:.1f}') for _, x in st) + '</tr>'])
sr = R['kx_sens_re']
sens2 = table(['<th>再inの高値日数</th>'] + [f'<th>{n}日</th>' for n, _, _ in sr],
              ['<tr><td>15%で売り</td>' + ''.join(cell(x, kh['x'], lambda v: f'{v:.1f}') for _, x, _ in sr) + '</tr>',
               '<tr><td>18%で売り</td>' + ''.join(cell(x, kh['x'], lambda v: f'{v:.1f}') for _, _, x in sr) + '</tr>'])
shift_rows = [f'<tr><td>{jd(s["d"])}に買った場合</td><td class="n base">{f2(s["hold"])}</td>' + ''.join(cell(x, s['hold']) for x in s['r']) + '</tr>'
              for s in R['kx_shift']]
shift_table = table(th('買った日', '持ち続け', '15%で売り', '18%で売り', '25%で売り', '50日線で売り'), shift_rows)

# ---------------------------------------------------------------- 02 半導体12銘柄
r7 = R['r7']
sel_rows = []
for s in R['sel_rows']:
    tds = ''.join(cell(x, s['hold'], sub=f'<br><span class="sub">{pc(dd)}・{n}回</span>') for x, dd, n in s['r'])
    sel_rows.append(f'<tr{" class=hl" if s["c"] in ("285A", "4062") else ""}><td>{s["name"]}（{s["c"]}）</td><td class="n">{pc(s["ytd"], True)}</td>'
                    f'<td class="n">{jd(s["start"])}</td><td class="n base">{f2(s["hold"])}<br><span class="sub">{pc(s["hdd"])}</span></td>{tds}</tr>')
sel_table = table(th('銘柄', '年初来', '買った日', '持ち続け') + [f'<th title="{l}">{s}</th>' for s, l in zip(r7, R['r7l'])], sel_rows)


def pool_table():
    P = R['pool']
    rows = []
    for key, lab in (('sel', f'選抜{P["sel"]["n"]}銘柄'), ('selx', '選抜（キオクシア除く）'), ('wide', f'母集団{P["wide"]["n"]}銘柄')):
        tds = ''.join(f'<td class="n {tier(v)}" title="持ち続けに勝った銘柄数 {w}／{P[key]["n"]}">{v:.2f}<br><span class="sub">勝ち{w}</span></td>' for v, w, _ in P[key]['r7'])
        rows.append(f'<tr><td>{lab}</td>{tds}<td class="n">{P[key]["beat"]}／441</td></tr>')
    return table(th('対象') + [f'<th title="{l}">{s}</th>' for s, l in zip(r7, R['r7l'])] + th('持ち続けに勝ったルール数'), rows)


top_wide = ''.join(f'<tr><td>{k}</td>{rcell(v)}<td class="n">{w}／{R["pool"]["wide"]["n"]}</td><td class="n">{d*100:+.0f}pt</td></tr>'
                   for k, v, w, d in R['pool']['wide']['top'])
top_table = table(th('ルール（母集団で上位）', '持ち続け比', '勝った銘柄', '最大下落の改善'), [top_wide])

ib_tr = ''.join(f'<li><b>{k}で売り</b>：{trades_html(v)}</li>' for k, v in R['ibiden_trades'].items())

# ---------------------------------------------------------------- 03 戦争
war_html = []
for w in R['war'][:4] + R['war'][4:5]:
    rows = []
    base = w['rows'][0]
    for r in w['rows']:
        hl = ' class=hl' if r['lab'] == 'なし' else ''
        rows.append(f'<tr{hl}><td>{r["lab"]}</td>{cell(r["kx"][0], base["kx"][0])}{cell(r["ib"][0], base["ib"][0])}'
                    f'{rcell(r["sel"])}<td class="n">{r["sel_up"]}</td>{rcell(r["wide"])}<td class="n">{r["wide_up"]}</td></tr>')
    war_html.append(f'<h3>{w["rule"]}</h3>' + table(th('戦争の例外', 'キオクシア', 'イビデン', '選抜12銘柄（例外なし比）', '良くなった数', f'母集団{R["wide_n2"]}銘柄（例外なし比）', '良くなった数'), rows))
war_html = ''.join(war_html)

# ---------------------------------------------------------------- 04 6/23から
J = R['jun']


def jun_table(c, nm):
    h = J[c]['hold']
    rows = [f'<tr class="hl"><td>持ち続け</td><td class="n base">{f2(h[0])}（{pc(h[0]-1, True)}）</td><td class="n">{pc(h[1])}</td><td class="n base">{f2(h[0])}</td><td></td></tr>']
    for i, lab in enumerate(R['r4']):
        b, f = J[c]['buy'][i], J[c]['flat'][i]
        rows.append(f'<tr><td>{lab}</td>{cell(b["x"], h[0], sub=f" （{pc(b["x"]-1, True)}）")}<td class="n">{pc(b["dd"])}</td>'
                    f'{cell(f["x"], h[0])}<td style="text-align:left">{trades_html(b["trades"])}</td></tr>')
    return f'<h3>{nm}（6/23の寄り {J[c]["px"]:,.0f}円）</h3>' + table(th('ルール', '6/23に買った場合', '最大下落', '持たずに合図を待った場合', '売買（6/23に買った場合）'), rows)


jp_rows = []
for p in R['jun_pool']:
    jp_rows.append(f'<tr><td>{p["lab"]}・{"6/23に買う" if p["mode"]=="buy" else "合図を待つ"}</td><td class="n base">{f2(p["hold"])}</td>'
                   + ''.join(cell(x, p['hold'], sub=f'<br><span class="sub">勝ち{w}／{p["n"]}</span>') for x, w in p['r']) + '</tr>')
jun_pool = table(th('対象', '持ち続け', '15%で売り', '18%で売り', '25%で売り'), jp_rows)

# ---------------------------------------------------------------- 05 過去の相場
hrows = []
for h in R['hist']:
    for k, p in enumerate(h['pts']):
        lab = (f'<b>{h["name"]}</b>（{h["c"]}）<br><span class="sub">買い {jd(h["start"])}（実値{h["start_px"]:,.0f}円）→ 天井 {jd(h["peak"])}（{h["peak_px"]:,.0f}円）</span>'
               if k == 0 else '')
        hrows.append(f'<tr{" class=hl" if k == 0 else ""}><td>{lab}</td><td class="n">{p["lab"]}<br><span class="sub">{jd(p["d"])}</span></td>'
                     f'<td class="n base">{f2(p["hold"][0])}<br><span class="sub">{pc(p["hold"][1])}</span></td>'
                     + ''.join(cell(x, p['hold'][0], sub=f'<br><span class="sub">{pc(dd)}・{n}回</span>') for x, dd, n in p['r'])
                     + f'<td class="n">{p["beat"]}／441</td></tr>')
hist_table = table(th('銘柄', '時点', '持ち続け', '15%で売り', '18%で売り', '25%で売り', '50日線で売り・売値超で再in', '441通り中の勝ち'), hrows)

# ---------------------------------------------------------------- 06 半導体全般・天井
cyc_html = []
for c in R['cyc']:
    rows_ = c['rows']; n = len(rows_)
    M = np.array([r['r'] for r in rows_]); up = np.array([r['up'] for r in rows_]); days = np.array([r['days'] for r in rows_])
    rows = []
    for i, lab in enumerate(R['r6']):
        v = M[:, i]
        rows.append(f'<tr><td>{lab}</td>{rcell(float(np.exp(np.log(v).mean())))}{rcell(float(np.median(v)))}'
                    f'<td class="n">{int((v >= 1.005).sum())}</td><td class="n">{int(((v > 0.995) & (v < 1.005)).sum())}</td>'
                    f'{rcell(float(v.max()))}{rcell(float(v.min()))}</tr>')
    gw = np.array([r['gwin'] for r in rows_])
    q = np.quantile(up, [1/3, 2/3]); bands = [up <= q[0], (up > q[0]) & (up <= q[1]), up > q[1]]
    trows = []
    for lab, m in zip(('小', '中', '大'), bands):
        trows.append(f'<tr><td>上昇幅{lab}（{int(m.sum())}銘柄・中央値{np.median(up[m]):.2f}倍・{np.median(days[m]):.0f}日）</td>'
                     + ''.join(rcell(float(np.exp(np.log(M[m, i]).mean()))) for i in range(3)) + '</tr>')
    topb = sorted(rows_, key=lambda r: -r['up'])[:12]
    brows = [f'<tr><td>{r["name"]}（{r["c"]}）</td><td class="n">{jd(r["start"])}→{jd(r["peak"])}</td><td class="n base">{f2(r["up"])}</td>'
             + ''.join(rcell(x) for x in r['r']) + f'<td class="n">{r["gwin"]}</td></tr>' for r in topb]
    cyc_html.append(f'''<h3>{c["lab"]}：{n}銘柄、天井までの持ち続けは中央値{np.median(up):.2f}倍（{np.median(days):.0f}営業日）</h3>
{table(th('ルール', '持ち続け比（幾何平均）', '中央値', '勝ち', '引き分け', '最良', '最悪'), rows)}
<p class="small">441通りの総当たりで、持ち続けに勝ったルールは1銘柄あたり中央値{np.median(gw):.0f}通り。1通りも勝てなかった銘柄が{int((gw == 0).sum())}。</p>
{table(th('天井までの上昇幅', '15%で売り', '18%で売り', '25%で売り'), trows)}
<details><summary class="small">天井までの上昇が大きかった12銘柄（クリックで開く）</summary>
{table(th('銘柄', '買い→天井', '持ち続け') + [f'<th>{x.split("／")[0]}</th>' for x in R['r6']] + th('441中の勝ち'), brows)}</details>''')
cyc_html = ''.join(cyc_html)

c0 = R['cyc'][0]['rows']; M0 = np.array([r['r'] for r in c0])
t18_geo = float(np.exp(np.log(M0[:, 1]).mean()))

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
  <p class="sub">値動きだけで決める「損切り」と「買い直し（再in）」のルールで、単に持ち続けるより成績がよくなるか。2025年9月に新高値を抜けたキオクシアから始め、半導体株・過去の大相場まで同じルールで試しました。<b>キオクシアでは結果論として持ち続けの2.7倍になるルールが作れたが、勝てたのは6/22の天井後の暴落を避けたからで、天井の時点ではほぼすべてのルールが持ち続けに負けていた。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--slate)"><div class="lbl">キオクシア<br>持ち続け（25/9/11→現在）</div><div class="big">{kh["x"]:.1f}倍</div><div class="foot">最大下落 {pc(kh["dd"])}</div></div>
    <div class="card" style="--c:var(--brass)"><div class="lbl">同・高値から15%下落で売り<br>20日高値更新で再in</div><div class="big">{best["x"]:.1f}倍</div><div class="foot">最大下落 {pc(best["dd"])}・買い{best["n"]}回</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">天井（6/22）の時点で<br>持ち続けに勝ったルール</div><div class="big">{G["beat_peak"]}<span style="font-size:18px">／441</span></div><div class="foot">現在の時点では {G["beat"]}／441</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">半導体{len(c0)}銘柄の天井時点<br>18%ルールの持ち続け比</div><div class="big">{t18_geo:.2f}</div><div class="foot">幾何平均・今回の上昇局面</div></div>
  </div>
  {LEGEND}
</header>

<section>
  <h2><span class="n">01</span>問い</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-17、同じ会話で順に</p>
  <blockquote class="req">去年の9月ごろの当時の新高値抜けた頃から今日までのキオクシアについて、少なくとも結果論としてでいいから、値動きのみの損切りルールと、再inルールを考えて、単に現物で持ち続けるよりも成績のよかったルールが作れそうか考えて</blockquote>
  <blockquote class="req">年初来騰落率が高い半導体系の中から銘柄を抜き出して、それらも合わせて調べて。また、イビデンも。イラン戦争については例外として、値動き以外のルールを作ってもいい。</blockquote>
  <blockquote class="req">同じルールを6月23日から現在までで適用した場合は、どうなる？</blockquote>
  <blockquote class="req">同じルールを2021年の新高値天井つけるまでの、M3 とか2022年の船系とか23年の三菱重工とか24年の藤倉のチャートで試してみて。</blockquote>
  <blockquote class="req">半導体系全般についても、持ち続けと損切りルールの中で、天井の時点での成績比較について調べて。</blockquote>
  <p class="lead"><b>答え：</b>キオクシア1銘柄に後から合わせれば、持ち続けを大きく上回るルールは作れる。ただし他の半導体株・過去の大相場では上回らず、天井の時点で比べると持ち続けがほぼ全勝。損切りルールは「上昇の一部を払って、天井後の暴落の多くを避ける保険」として働き、利益を上乗せする手段にはなっていない。</p>
</section>

<section>
  <h2><span class="n">02</span>ルールと約定の決まり</h2>
  <ul>
    <li><b>売りルール（21種）</b>：買ってからの最高終値から○%下落（8〜40%）／○日移動平均を終値で割る（5〜75日）／直近○日の最安値を終値で割る（5〜60日）</li>
    <li><b>再inルール（21種）</b>：直近○日の終値の最高値を超える（5〜60日）／上場来高値を超える／売った値段を超える／○日線を回復／売ってからの底から+○%／再inしない</li>
    <li>組み合わせ <b>21×21＝441通り</b>を総当たり。表に出しているのは主な数本。</li>
    <li>判定は終値、約定は<b>翌営業日の始値</b>。寄らずのストップ安・高（高値＝安値）の日は約定できず翌日以降に持ち越す。売買コストは片道0.1%。</li>
    <li>税は原則無視。キオクシアだけ特定口座（源泉あり）の概算を併記。</li>
    <li>株価はYahoo Finance日足（分割調整済み）。最終日 {R["asof"]} は<b>前場引け時点</b>の値。過去の大相場（05）は配当込みの調整後株価で計算し、売っている間は配当を受け取らない扱い。</li>
  </ul>
  <p class="small"><span class="badge i">AIの解釈</span>「新高値抜け」はキオクシアについては2025年3月の上場来高値（分割調整後で高値{km["prev_high"]:,.0f}円）を終値で抜けた {jd("2025-09-10")}（終値{km["signal_close"]:,.0f}円）とし、翌日 {jd(km["start"])} の寄り {km["start_px"]:,.0f}円で買ったとした。他の銘柄は「52週高値（05は過去3年の高値）を終値で初めて抜けた翌日の寄り」で機械的に決めた。</p>
</section>

<section>
  <h2><span class="n">03</span>キオクシア：結果論ではルールが勝つ</h2>
  <p class="lead">持ち続けは{kh["x"]:.1f}倍だったが、高値から15%下落で売り・20日高値更新で再inするルールは{best["x"]:.1f}倍。最大下落も{pc(kh["dd"])}→{pc(best["dd"])}に縮む。ただし天井の6/22時点では、どのルールも持ち続け（{kh["peak"]:.1f}倍）に届いていない。</p>
  {kx_table}
  <p class="small">売買（15%で売り・20日高値で再in）：{trades_html(best["trades"])}<br>2回の再inはどちらも売値より高く買い直している。勝ったのは6/24に降りて戻らなかったから。株価は分割調整後（実際の当時の株価は3倍）。</p>
  <h3>441通りの総当たり（現在の時点）</h3>
  <p class="small">数字は資産倍率。持ち続け＝{G["hold"]:.2f}倍。441通り中{G["beat"]}通りが持ち続けを上回った（中央値{G["median"]:.1f}倍）。</p>
  {heat("x", G["hold"])}
  <h3>同じ441通りを天井（6/22）の時点で見ると</h3>
  <p class="small">持ち続け＝{G["hold_peak"]:.2f}倍。上回ったのは{G["beat_peak"]}通りだけで、どれも勝ち幅はわずか。現在の時点との違いは、天井後の暴落を避けたかどうかだけ。</p>
  {heat("xp", G["hold_peak"])}
</section>

<section>
  <h2><span class="n">04</span>後付けの当てはめになっていないか</h2>
  <p class="lead">前半でよかったルールほど後半で悪い（天井で分けると順位相関{R["kx_cuts"][2]["corr"]:+.2f}）。前半の成績から後半に効くルールを選ぶことはできなかった。</p>
  {cuts_table}
  <h3>売りの下落幅を1%刻みで動かす</h3>
  {sens1}
  <h3>再inの高値日数を動かす</h3>
  <p class="small">売りの幅にはそれほど敏感ではないが、再inを10〜12日高値にすると持ち続けとほぼ同じまで落ちる。</p>
  {sens2}
  <h3>買った日をずらす</h3>
  {shift_table}
</section>

<section>
  <h2><span class="n">05</span>年初来上位の半導体12銘柄とイビデン</h2>
  <p class="lead">売買代金が1日100億円以上の半導体関連から、年初来騰落率の上位12銘柄を機械的に選んだ（イビデンは6位で含まれる）。キオクシアほどの差は出ず、銘柄ごとに勝ち負けが分かれる。</p>
  {sel_table}
  <p class="small">各セルの下段は最大下落と買い回数。買いは各銘柄が2025年9月以降に52週高値を初めて抜けた翌日の寄り。</p>
  <h3>イビデンの売買</h3>
  <ul>{ib_tr}</ul>
  <p class="small">イビデンでは441通り中{R["ibiden_grid_beat"]}通りが持ち続けを上回った。</p>
  <h3>銘柄をまとめると（持ち続け比の幾何平均）</h3>
  <p class="lead">年初来で選んでいない母集団{R["pool"]["wide"]["n"]}銘柄（売買代金10億円以上）では、15〜25%ルールはどれも持ち続けを下回る。最大下落は平均で浅くなる。</p>
  {pool_table()}
  {top_table}
  <p class="small"><span class="badge i">AIの解釈</span>母集団の上位は「下落幅35〜40%・再inしない／最高値で再in」で、実質「大きく崩れたら降りて戻らない」ルール。今回の上昇局面の終わりに大きく下げた銘柄が多かったため。</p>
</section>

<section>
  <h2><span class="n">06</span>イラン戦争の例外（値動き以外のルール）</h2>
  <p class="lead">日付は報道で確定した。米国とイスラエルの攻撃開始が2/28（土）で東京の初取引は3/2、停戦が日本時間4/8朝、6月の覚書の破綻と戦闘再開が7/8（東京では7/9に反映）。ニュースのあと最初に取引できる寄りで約定させた。</p>
  {war_html}
  <p class="small"><span class="badge i">AIの解釈</span>改善は数%程度で、戦争1回分の結果にすぎない。「戦争中は損切りを止める」が効いたのは停戦が約5週間と早かったから。7月の戦闘再開に同じ例外を当てはめて持ち続けていたら、その後の暴落（キオクシアは7/7終値24,133円→現在9,679円、分割調整後）をまともに受けた。</p>
</section>

<section>
  <h2><span class="n">07</span>天井翌日（6/23）から当てはめると</h2>
  <p class="lead">下落局面だけを切り出したので、損切りルールが勝つのは当然に近い。利益が出たルールはなく、「損を小さくした」だけ。</p>
  {jun_table("285A", "キオクシア")}
  {jun_table("4062", "イビデン")}
  <h3>銘柄をまとめると（幾何平均）</h3>
  {jun_pool}
</section>

<section>
  <h2><span class="n">08</span>過去の大相場：エムスリー・海運・三菱重工・フジクラ</h2>
  <p class="lead">天井の時点では6つすべてで持ち続けの勝ち。天井後まで含めて勝ったのは、天井から戻らなかったエムスリーだけ。フジクラは天井から−74%下げても持ち続けが上だった。</p>
  {hist_table}
  <p class="small">配当込みの調整後株価で計算。買いは過去3年の高値を終値で初めて抜けた翌日の寄り（エムスリーは2019/10）。海運の「天井」は2021〜22年の最高値。三菱重工・フジクラは天井が2026年なので「天井1年後」は省略。実値は分割調整後。<br><span class="badge i">AIの解釈</span>海運や三菱重工は2〜3年かけて上がり、その間に4〜12回振り落とされて高く買い直した。キオクシアは1年弱の一直線の上昇で売買が3回だけだった。</p>
</section>

<section>
  <h2><span class="n">09</span>半導体株全般：天井の時点での比較</h2>
  <p class="lead">売買代金10億円以上の半導体関連で、52週高値を抜けた翌日に買い、その銘柄の天井の日で比べた。持ち続けは天井の日に資産が最大になるため、ルールが勝つには売値より安く買い直す必要があり、上昇相場ではほぼ起きない。<b>天井の時点で比べると、15〜18%ルールは成果の1〜2割、大きく上げた銘柄では2〜3割を取り損ねる。</b></p>
  {cyc_html}
  <p class="small">「勝ち」は持ち続けを0.5%以上上回ったもの、「引き分け」は±0.5%以内（多くは一度も売らなかった銘柄）。</p>
</section>

<section>
  <h2><span class="n">10</span>まとめと限界</h2>
  <div class="caveats">
    <div class="cv"><h4>使うなら「保険」として</h4><p>キオクシアでは「高値から18%下落で売り、20日高値更新で再in」が候補（15%はキオクシアに合いすぎている）。期待できるのは利益の上乗せではなく、−80%級の下落を−30〜50%程度に抑えること。保険料は上昇相場でのリターンの数割。</p></div>
    <div class="cv"><h4>天井で負ける分と暴落で避ける分のどちらが大きいかは、値動きだけでは事前に分からない</h4><p>キオクシアやエムスリーのように天井後に戻らなければルールが勝ち、海運やフジクラのように高値圏が続けば持ち続けが勝つ。この見分けを値動きだけでつけるルールは、今回試した範囲では見つからなかった。</p></div>
    <div class="cv"><h4>選び方の偏り</h4><p>キオクシア・過去の大相場の6銘柄・年初来上位12銘柄は、どれも大きく上がったことを知ってから選んでいる。母集団（{R["wide_n2"]}銘柄）も半導体関連としてAIが列挙したもので、データが取れなかった{len(R["uni_err"])}銘柄（上場廃止の可能性あり）を除いている。</p></div>
    <div class="cv"><h4>約定と税</h4><p>翌日寄りでの約定は実際に取れる値だが、寄りの値段で大口が約定できるとは限らない。税は一部を除き無視しており、売買の多いルールほど課税の繰り延べ効果を失う分だけ実際は不利になる。</p></div>
  </div>
</section>

<footer>
  集計：Claude（2026-12-17）。株価：Yahoo Finance 日足。イラン戦争の日付：<a href="https://en.wikipedia.org/wiki/2026_Iran_war_ceasefire" target="_blank" rel="noopener">Wikipedia「2026 Iran war ceasefire」</a>、<a href="https://www.smd-am.co.jp/market/ichikawa/2026/04/irepo260408/" target="_blank" rel="noopener">三井住友DSアセットマネジメント 市川レポート（2026-04-08）</a>。スクリプトはリポジトリの <code>kensho_stoploss/</code>（fetch.py → analyze.py → build_page.py。engine.py が売買の本体、results.json が計算結果、universe.json が半導体の母集団）。投資判断の推奨ではありません。
</footer>
</div>
</body>
</html>
'''
open(os.path.join(ROOT, 'docs', 'kensho_stoploss.html'), 'w', encoding='utf-8').write(html)
print('written', len(html))
