"""results.json から docs/kensho_zouhai.html を作る。

使い方: python kensho_zouhai/build_page.py
results.json は analyze.py が作る（1行1件の増配開示に、発表時の反応と1ヶ月後の騰落率を付けたもの）。
"""
import json, math, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()


def pval(k, n):
    """二項検定（p=0.5、両側、正規近似）"""
    if n == 0:
        return float('nan')
    z = (k - n / 2) / math.sqrt(n / 4)
    return math.erfc(abs(z) / math.sqrt(2))


def stats(xs):
    n = len(xs)
    up = sum(x['r1'] > 0 for x in xs)
    dn = sum(x['r1'] < 0 for x in xs)
    exc = [x['r1a'] - x['rb'] for x in xs]
    win = sum(e > 0 for e in exc)
    return dict(n=n, up=up, dn=dn, fl=n - up - dn,
                upr=up / n, dnr=dn / n,
                bup=sum(x['rb'] > 0 for x in xs) / n,
                win=win, winr=win / n, p=pval(win, n),
                med=st.median(x['r1'] for x in xs),
                exmed=st.median(exc))


def pct(v, sign=False):
    s = f'{v*100:+.2f}%' if sign else f'{v*100:.1f}%'
    return s


def cls(v):
    return 'pos' if v > 0 else ('neg' if v < 0 else '')


pos = [x for x in R if x['react'] > 0]
neg = [x for x in R if x['react'] <= 0]
rows = [
    ('<b>発表時に株価が上がった増配</b>', pos, True),
    ('発表時に+3%以上上がった', [x for x in pos if x['react'] >= 0.03], False),
    ('発表時に+5%以上上がった', [x for x in pos if x['react'] >= 0.05], False),
    ('発表時に+10%以上上がった', [x for x in pos if x['react'] >= 0.10], False),
    ('上がった例・プライム', [x for x in pos if x['mkt'] == '東証Ｐ'], False),
    ('上がった例・スタンダード／グロース', [x for x in pos if x['mkt'] != '東証Ｐ'], False),
    ('参考：発表時に横ばい・下落', neg, False),
    ('参考：増配すべて', R, False),
]
years = ['2023', '2024', '2025', '2026']
yrows = [(f'{y}年', [x for x in pos if x['base_day'].startswith(y)]) for y in years]
P = stats(pos)


def trow(label, xs, hl):
    s = stats(xs)
    return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]:,}</td>'
            f'<td class="n">{pct(s["upr"])}</td><td class="n">{pct(s["dnr"])}</td>'
            f'<td class="n">{pct(s["bup"])}</td><td class="n">{pct(s["winr"])}</td>'
            f'<td class="n">{s["p"]:.2f}</td>'
            f'<td class="n {cls(s["med"])}">{pct(s["med"], True)}</td>'
            f'<td class="n {cls(s["exmed"])}">{pct(s["exmed"], True)}</td></tr>')


HEAD = ('<tr><th>対象</th><th>件数</th><th>1ヶ月後に上</th><th>1ヶ月後に下</th>'
        '<th>同じ期間にTOPIXが上昇</th><th>TOPIXを上回った割合</th><th>p値</th>'
        '<th>騰落率の中央値</th><th>TOPIX比の中央値</th></tr>')
main_table = ''.join(trow(l, xs, h) for l, xs, h in rows)
year_table = ''.join(trow(l, xs, False) for l, xs in yrows)

# 年別の棒グラフ：1ヶ月後に上だった割合 と 同じ期間にTOPIXが上がった割合
W, H, pl, pb, pt = 640, 250, 44, 34, 14
gw = (W - pl - 10) / len(yrows)
bars = []
for i, (lab, xs) in enumerate(yrows):
    s = stats(xs)
    for j, (v, col, name) in enumerate([(s['upr'], 'var(--brass)', '上'), (s['bup'], 'var(--slate)', 'T')]):
        bh = (H - pb - pt) * v
        x = pl + i * gw + gw * 0.18 + j * gw * 0.33
        y = H - pb - bh
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{gw*0.3:.1f}" height="{bh:.1f}" fill="{col}"/>'
                    f'<text x="{x+gw*0.15:.1f}" y="{y-4:.1f}" text-anchor="middle" font-size="11" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{v*100:.0f}%</text>')
    bars.append(f'<text x="{pl+i*gw+gw/2:.1f}" y="{H-pb+18}" text-anchor="middle" font-size="12" fill="var(--ink-2)">{lab}（{s["n"]}件）</text>')
grid = []
for g in (0, .25, .5, .75, 1):
    y = H - pb - (H - pb - pt) * g
    grid.append(f'<line x1="{pl}" x2="{W-10}" y1="{y:.1f}" y2="{y:.1f}" stroke="var(--line)" stroke-width="{1.4 if g==.5 else .7}" {"stroke-dasharray=\"3 3\"" if g==.5 else ""}/>'
                f'<text x="{pl-6}" y="{y+4:.1f}" text-anchor="end" font-size="11" fill="var(--ink-3)" font-family="IBM Plex Mono,monospace">{g*100:.0f}%</text>')
svg = f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="年別の上昇割合とTOPIXの上昇割合">{"".join(grid)}{"".join(bars)}</svg>'

first, last = min(x['dt'][:10] for x in R), max(x['dt'][:10] for x in R)
p5 = stats([x for x in pos if x['react'] >= 0.05])

html = f'''<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>増配で上がった株の1ヶ月後</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <div class="eyebrow">仮説検証等 ／ 2026-12-15 ／ 自動更新なし</div>
  <h1>増配で上がった株の1ヶ月後</h1>
  <p class="sub">増配を発表して株価が上がった銘柄は、その後1ヶ月も上がりやすいか。{first}〜{last}の日本株の増配開示{len(R):,}件のうち、発表時に株価が上がった{P["n"]:,}件を、発表翌営業日の終値から1ヶ月後まで追いました。<b>1ヶ月後に上だったのは{pct(P["upr"])}だが、同じ期間のTOPIXを上回ったのは{pct(P["winr"])}で、増配を見てからの優位性はない。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--brass)"><div class="lbl">1ヶ月後に<br>上だった割合</div><div class="big">{pct(P["upr"])}</div><div class="foot">{P["up"]:,}件 ／ n={P["n"]:,}</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">1ヶ月後に<br>下だった割合</div><div class="big">{pct(P["dnr"])}</div><div class="foot">{P["dn"]:,}件（変わらず{P["fl"]}件）</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">同じ1ヶ月で<br>TOPIXが上がった割合</div><div class="big">{pct(P["bup"])}</div><div class="foot">同じ日付で比較</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">TOPIXを<br>上回った割合</div><div class="big">{pct(P["winr"])}</div><div class="foot">p={P["p"]:.2f}（五分と区別できない）</div></div>
  </div>
</header>

<section>
  <h2><span class="n">01</span>問いと答え</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-15</p>
  <blockquote class="req">過去の、増配によって株価が上がった例のうち、増配発表の次の日の終値を基準に、一ヶ月後の株価が上だった割合と下だった割合を、調べて</blockquote>
  <p class="lead">上だった割合は{pct(P["upr"])}、下だった割合は{pct(P["dnr"])}。ただしこの4年間は上げ相場で、同じ日付の1ヶ月でTOPIXが上がった割合は{pct(P["bup"])}ありました。TOPIXと比べると上回ったのは{pct(P["winr"])}で、増配で上がった銘柄がその後も市場より上がりやすいとは言えません。</p>
  <p class="small"><span class="badge m">原文ママ</span>本人の結論（2026-12-15）：「増配を見てからの優位性はない」</p>
  <p class="small"><span class="badge i">AIの解釈</span>「増配によって株価が上がった」は、増配発表を初めて織り込めた日の終値が前日終値より高かったもの、としました。増配と決算が同時のことが多く、上がった理由が増配だけとは限りません。</p>
</section>

<section>
  <h2><span class="n">02</span>区分別の結果</h2>
  <p class="lead">発表時の上げ幅が大きいほど1ヶ月後の成績は少し良くなるが、+5%以上でもTOPIXを上回ったのは{pct(p5["winr"])}（p={p5["p"]:.2f}）で、偶然と区別できない。</p>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{main_table}</tbody></table></div>
  <p class="small">「TOPIXを上回った割合」は配当込みの騰落率とTOPIX連動ETF（1306、分配金込み）の騰落率を比べたもの。p値は「上回る確率が五分」とした二項検定（両側）で、0.05未満なら偶然では出にくい差です。騰落率の中央値は配当落ちを含まない終値ベース。</p>
</section>

<section>
  <h2><span class="n">03</span>年別：上がった割合は相場次第</h2>
  <p class="lead">1ヶ月後に上だった割合は年によって49〜65%と動き、TOPIXが上がった年ほど高い。増配の効果というより相場全体の動きで説明できます。</p>
  <figure>{svg}
  <figcaption><span class="tag" style="background:var(--brass)"></span>発表時に上がった増配のうち、1ヶ月後に上だった割合　<span class="tag" style="background:var(--slate)"></span>同じ期間にTOPIXが上がった割合。年は基準日（発表翌営業日）の年。2022年12月分（{P["n"]-sum(len(x) for _, x in yrows)}件）は件数が少ないので省略。</figcaption></figure>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{year_table}</tbody></table></div>
</section>

<section>
  <h2><span class="n">04</span>数え方</h2>
  <ol>
    <li>増配の発表：<a href="https://kabutan.jp/disclosures/" target="_blank" rel="noopener">株探の適時開示</a>（決算・業績修正・配当の区分）で、タイトルに「増配」を含む開示。発表日時もここから取りました。同じ銘柄・同じ日の複数の開示は1件にまとめています。</li>
    <li>発表時の反応：発表を初めて織り込めた日の終値と前日終値の比較。大引け（2024-11-04までは15:00、2024-11-05以降は15:30）より後の発表は翌営業日で判定。</li>
    <li>基準：発表日の翌営業日の終値。</li>
    <li>1ヶ月後：基準日から暦で1ヶ月後の日の終値。休場ならその次の営業日。</li>
    <li>株価：Yahoo Finance 日足（分割調整済みの終値と、配当込みの調整後終値）。TOPIXの代わりにTOPIX連動ETF（1306）。</li>
  </ol>
</section>

<section>
  <h2><span class="n">05</span>限界</h2>
  <ul>
    <li>決算短信の本文だけで増配を発表したケースは入っていません。対象は増配全体の一部で、別途「増配のお知らせ」を出す会社に偏っています。</li>
    <li>期間は約4年で、大半が上げ相場でした。下げ相場での結果は確かめていません。</li>
    <li>上場廃止になった銘柄は株価が取れず、抜けている可能性があります。</li>
    <li>増配と決算・業績修正が同時の例が多く、発表時の上げには決算内容の影響が混ざっています。</li>
  </ul>
</section>

<footer>
  集計：Claude（2026-12-15）。開示：<a href="https://kabutan.jp/disclosures/" target="_blank" rel="noopener">株探 適時開示</a>。株価：Yahoo Finance 日足。スクリプトとデータはリポジトリの <code>kensho_zouhai/</code>（再現は scrape.py → analyze.py → build_page.py。events.jsonl が収集した増配開示、results.json が1件ごとの計算結果）。
</footer>
</div>
</body>
</html>
'''
open(os.path.join(ROOT, 'docs', 'kensho_zouhai.html'), 'w', encoding='utf-8').write(html)
print('wrote docs/kensho_zouhai.html', len(html))
