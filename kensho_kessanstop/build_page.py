"""results.json から docs/kensho_kessanstop.html を作る。

使い方: python kensho_kessanstop/build_page.py
再現の順番: fetch_yahoo.py → detect.py → fetch_disc.py → analyze.py → (results.json に整形) → build_page.py
results.json は1行1件（決算短信か業績修正の翌朝にストップ高で引けた件）。ret が null の件は40営業日がまだ経っていない。
"""
import json, os, statistics as st, html as H

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ALL = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
R = [x for x in ALL if x['ret'] is not None]
PENDING = len(ALL) - len(R)
PURE = ('決算', '業績', '配当', '剰余金', '差異', '説明資料', '補足', '計上', '株主還元', '自己株式', '月次')


def stats(xs):
    rs = [x['ret'] for x in xs]
    n = len(rs)
    up = sum(v > 0 for v in rs)
    dn = sum(v < 0 for v in rs)
    return dict(n=n, up=up, dn=dn, fl=n - up - dn, upr=up / n, dnr=dn / n,
                mean=st.mean(rs), med=st.median(rs))


def pct(v, sign=False):
    return f'{v*100:+.2f}%' if sign else f'{v*100:.1f}%'


def cls(v):
    return 'pos' if v > 0 else ('neg' if v < 0 else '')


def trow(label, xs, hl=False):
    s = stats(xs)
    return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]:,}</td>'
            f'<td class="n">{pct(s["upr"])}</td><td class="n">{pct(s["dnr"])}</td><td class="n">{s["fl"]}</td>'
            f'<td class="n {cls(s["mean"])}">{pct(s["mean"], True)}</td>'
            f'<td class="n {cls(s["med"])}">{pct(s["med"], True)}</td></tr>')


HEAD = ('<tr><th>対象</th><th>件数</th><th>40営業日後に上</th><th>40営業日後に下</th><th>同値</th>'
        '<th>平均騰落率</th><th>中央値</th></tr>')

rows = [
    ('<b>全体</b>', R, True),
    ('決算短信のみ', [x for x in R if x['kinds'] == ['kessan']]),
    ('業績修正のみ（短信なし）', [x for x in R if x['kinds'] == ['shusei']]),
    ('決算短信と業績修正が同時', [x for x in R if len(x['kinds']) == 2]),
    ('開示が決算関連だけ', [x for x in R if all(any(k in t for k in PURE) for t in x['titles'])]),
    ('他の材料の開示も同時', [x for x in R if not all(any(k in t for k in PURE) for t in x['titles'])]),
    ('参考：公開買付の開示も同時', [x for x in R if x['tob']]),
]
main_table = ''.join(trow(*r) for r in rows)
wait_table = ''.join(trow(l, xs) for l, xs in [
    ('S高の翌営業日に上限未満で寄った', [x for x in R if x['days_to_base'] == 1]),
    ('2営業日目に寄った', [x for x in R if x['days_to_base'] == 2]),
    ('3営業日目以降に寄った', [x for x in R if x['days_to_base'] >= 3]),
])
years = sorted({x['T'][:4] for x in R})
yrows = [(f'{y}年', [x for x in R if x['T'][:4] == y]) for y in years]
year_table = ''.join(trow(l, xs) for l, xs in yrows)
P = stats(R)
rs = sorted(x['ret'] for x in R)
n = len(rs)
q = {k: rs[int(n * k)] for k in (.1, .25, .75, .9)}
trim = st.mean(rs[int(n * .01):int(n * .99)])

# 年別の棒グラフ：上だった割合
W, Hh, pl, pb, pt = 680, 250, 44, 34, 18
gw = (W - pl - 10) / len(yrows)
bars = []
for i, (lab, xs) in enumerate(yrows):
    s = stats(xs)
    v = s['upr']
    bh = (Hh - pb - pt) * v
    x = pl + i * gw + gw * 0.2
    y = Hh - pb - bh
    bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{gw*0.6:.1f}" height="{bh:.1f}" fill="var(--brass)"/>'
                f'<text x="{x+gw*0.3:.1f}" y="{y-4:.1f}" text-anchor="middle" font-size="10.5" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{v*100:.0f}%</text>'
                f'<text x="{pl+i*gw+gw/2:.1f}" y="{Hh-pb+16}" text-anchor="middle" font-size="11" fill="var(--ink-2)">{lab[2:4]}</text>')
grid = []
for g in (0, .25, .5, .75, 1):
    y = Hh - pb - (Hh - pb - pt) * g
    dash = 'stroke-dasharray="3 3"' if g == .5 else ''
    grid.append(f'<line x1="{pl}" x2="{W-10}" y1="{y:.1f}" y2="{y:.1f}" stroke="var(--line)" stroke-width="{1.4 if g==.5 else .7}" {dash}/>'
                f'<text x="{pl-6}" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="var(--ink-3)" font-family="IBM Plex Mono,monospace">{g*100:.0f}%</text>')
svg = f'<svg viewBox="0 0 {W} {Hh}" width="100%" role="img" aria-label="年別の上だった割合">{"".join(grid)}{"".join(bars)}</svg>'


def evrow(x):
    t = H.escape(' / '.join(x['titles']))
    return (f'<tr><td><a href="https://kabutan.jp/stock/?code={x["code"]}" target="_blank" rel="noopener">{x["code"]}</a></td>'
            f'<td>{H.escape(x["name"] or "")}</td><td class="n">{x["T"]}</td><td class="n">{x["base_date"]}</td>'
            f'<td class="n {cls(x["ret"])}">{pct(x["ret"], True)}</td><td class="small">{t[:140]}</td></tr>')


EVH = '<tr><th>コード</th><th>名称（Yahoo表記）</th><th>S高日</th><th>基準日</th><th>騰落率</th><th>前日引け後〜当日寄り前の開示</th></tr>'
best = ''.join(evrow(x) for x in sorted(R, key=lambda x: -x['ret'])[:10])
worst = ''.join(evrow(x) for x in sorted(R, key=lambda x: x['ret'])[:10])
first, last = min(x['T'] for x in R), max(x['T'] for x in R)
lastexit = max(x['exit_date'] for x in R)
S1 = stats(rows[3][1])
S2 = stats(rows[2][1])

page = f'''<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>決算でストップ高した株の2ヶ月後</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <div class="eyebrow">仮説検証等 ／ 2026-12-15集計 ／ 自動更新なし</div>
  <h1>決算でストップ高した株の2ヶ月後</h1>
  <p class="sub">前日の引け後に決算短信か業績予想の修正を出し、翌日ストップ高で引けた株を、{first}〜{last}の{P["n"]:,}件で追いました。基準は<b>S高の翌営業日以降で初めて値幅上限より下で寄った日の始値</b>、比べるのは<b>その40営業日後の終値</b>。<b>上だったのは{pct(P["upr"])}、下だったのは{pct(P["dnr"])}でほぼ半々。平均は{pct(P["mean"], True)}だが中央値は{pct(P["med"], True)}で、平均は少数の大化けが押し上げている。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--brass)"><div class="lbl">40営業日後に<br>上だった割合</div><div class="big">{pct(P["upr"])}</div><div class="foot">{P["up"]:,}件 ／ n={P["n"]:,}</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">40営業日後に<br>下だった割合</div><div class="big">{pct(P["dnr"])}</div><div class="foot">{P["dn"]:,}件（同値{P["fl"]}件）</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">平均騰落率</div><div class="big">{pct(P["mean"], True)}</div><div class="foot">上下1%除外で{pct(trim, True)}</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">騰落率の中央値</div><div class="big">{pct(P["med"], True)}</div><div class="foot">半分はこれより下</div></div>
  </div>
</header>

<section>
  <h2><span class="n">01</span>問いと答え</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-15</p>
  <blockquote class="req">過去のストップ高について遡れるだけ遡り、それが前日の決算発表または業績修正によるものについてのみ、集計対象にしてください。<br>それらの銘柄について、その後寄りついて始めてついた誰でも買える値を基準に、2ヶ月後の株価が上だった割合と、下だった割合、平均の騰落率率をまとめてください。</blockquote>
  <p class="lead">上だった割合は{pct(P["upr"])}、下だった割合は{pct(P["dnr"])}、平均騰落率は{pct(P["mean"], True)}（中央値{pct(P["med"], True)}）。決算でストップ高しても、寄った値で買って2ヶ月持つと勝ち負けは五分でした。</p>
  <p class="small"><span class="badge m">本人が選んだ定義</span>ストップ高＝<b>引け張り付きのみ</b> ／ 開示の時間＝<b>前営業日の引け後〜当日寄り前</b> ／ 基準＝<b>S高日の翌営業日以降</b>で初めて上限より下で寄った日の始値 ／ 2ヶ月後＝<b>40営業日後の終値</b></p>
  <p class="small"><span class="badge i">AIが決めた部分</span>「決算発表または業績修正」は、開示タイトルに「決算短信」か「業績予想（業績見通し）の修正」「上方修正／下方修正」を含むもの。上方・下方とも含め、配当予想だけの修正と訂正の開示は除外。他の材料（提携・自社株買いなど）が同時に出ていても含めた（下の表で分けて集計）。寄り値が値幅上限＝比例配分の日は「誰でも買える値」ではないとして飛ばした。</p>
</section>

<section>
  <h2><span class="n">02</span>区分別の結果</h2>
  <p class="lead">決算短信と業績修正が同時の件は上だった割合{pct(S1["upr"])}・中央値{pct(S1["med"], True)}とやや良く、短信なしの業績修正だけの件は{pct(S2["upr"])}・中央値{pct(S2["med"], True)}と悪い。</p>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{main_table}</tbody></table></div>
  <p class="small">「開示が決算関連だけ」は、同じ時間帯の開示タイトルがすべて決算・業績・配当・自己株式などの語を含むもの。<span class="badge i">AIの解釈</span>区分間の差が偶然かどうかは検定していません。</p>
</section>

<section>
  <h2><span class="n">03</span>寄るまでの日数</h2>
  <p class="lead">S高の翌日もストップ高で寄らず、上限より下で寄るまで日数がかかった件ほど、その後は悪い。3営業日目以降に寄った件は中央値が大きくマイナス。</p>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{wait_table}</tbody></table></div>
</section>

<section>
  <h2><span class="n">04</span>年別：年によって大きく違う</h2>
  <figure>{svg}
  <figcaption><span class="tag" style="background:var(--brass)"></span>40営業日後に上だった割合（年はS高日の年。2013年は9月から）</figcaption></figure>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{year_table}</tbody></table></div>
</section>

<section>
  <h2><span class="n">05</span>騰落率の散らばり</h2>
  <p class="lead">10%点 {pct(q[.1], True)} ／ 25%点 {pct(q[.25], True)} ／ 中央値 {pct(P["med"], True)} ／ 75%点 {pct(q[.75], True)} ／ 90%点 {pct(q[.9], True)}。最大 {pct(rs[-1], True)}、最小 {pct(rs[0], True)}。</p>
  <h3>上昇の大きかった10件</h3>
  <div class="scroll"><table><thead>{EVH}</thead><tbody>{best}</tbody></table></div>
  <h3>下落の大きかった10件</h3>
  <div class="scroll"><table><thead>{EVH}</thead><tbody>{worst}</tbody></table></div>
</section>

<section>
  <h2><span class="n">06</span>数え方</h2>
  <ol>
    <li>ストップ高：Yahoo Finance 日足を分割前の値段に戻し、終値＝高値で、前日終値からの上げ幅が制限値幅（またはその2倍＝値幅拡大）に一致した日。東証の個別株（ETF等を除く）。株探の時系列で8件を無作為に照合し、8件とも一致。</li>
    <li>決算・業績修正：<a href="https://kabutan.jp/" target="_blank" rel="noopener">株探</a>の銘柄別の開示一覧（2013年9月から）で、前営業日の大引け（2024-11-04までは15:00、2024-11-05以降は15:30）からS高当日9:00前までに出た開示。土日祝の開示も含む。</li>
    <li>基準：S高日の翌営業日から順に見て、始値がその日の値幅上限より下だった最初の日の始値。</li>
    <li>2ヶ月後：基準日から40営業日後の終値（その日に売買がなければ直前の終値）。騰落率は分割調整後の値で計算し、配当は含めない。</li>
    <li>40営業日がまだ経っていない{PENDING}件と、開示を取得できなかった11件は除外。最後の比較日は{lastexit}。</li>
  </ol>
</section>

<section>
  <h2><span class="n">07</span>限界</h2>
  <ul>
    <li><b>上場廃止になった銘柄は入っていない</b>（Yahooに日足が無い）。その後に破綻・廃止した銘柄が抜けるので、結果は実際より良く出ている可能性がある。大きさは未測定。</li>
    <li><b>市場全体（TOPIX等）との比較はしていない。</b>年ごとの差の多くは相場全体の動きかもしれないが、この表からは分からない。</li>
    <li>「決算によるS高」は開示のタイミングで判定しており、本当の原因が決算だったかは判定していない。</li>
    <li>Yahooの分割記録が実際と合わない銘柄は、値幅の判定から漏れている可能性がある。</li>
  </ul>
</section>

<footer>
  集計：Claude（2026-12-15、掲載 2026-12-20）。開示：株探 銘柄別ニュース（開示）。株価：Yahoo Finance 日足。スクリプトとデータはリポジトリの <code>kensho_kessanstop/</code>（results.json が1件ごとの結果。生データの data/ はリポジトリに含めない）。
</footer>
</div>
</body>
</html>
'''
open(os.path.join(ROOT, 'docs', 'kensho_kessanstop.html'), 'w', encoding='utf-8').write(page)
print('wrote docs/kensho_kessanstop.html', len(page))
