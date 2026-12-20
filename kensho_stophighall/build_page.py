"""results.json から docs/kensho_stophighall.html を作る。

使い方: python kensho_stophighall/build_page.py
再現: kensho_kessanstop/ の fetch_yahoo.py → detect.py で data/ を作ってから backtest.py → build_page.py
results.json は [起点年, 期間, 起点日, 期末日, ポートフォリオ騰落率, TOPIX(1306)騰落率, 買った銘柄数]。期間がまだ来ていないものは [起点年, 期間, null]。
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read()
PER = ['3ヶ月後', '半年後', '1年後', '2年後']
years = sorted({r[0] for r in R})
M = {(r[0], r[1]): r for r in R}
done = [r for r in R if r[2] is not None]
lose = sum(r[4] < r[5] for r in done)
plus = sum(r[4] > 0 for r in done)


def pct(v):
    return f'{v*100:+.1f}%'


def cls(v):
    return 'pos' if v > 0 else ('neg' if v < 0 else '')


def cell(r, k):
    if r is None or r[2] is None:
        return '<td class="n small">まだ</td>'
    v = r[k]
    return f'<td class="n {cls(v)}">{pct(v)}</td>'


head = '<tr><th>起点</th>' + ''.join(f'<th>{p}</th>' for p in PER) + '</tr>'
def table(k):
    return ''.join(f'<tr><td>{y}年（{next((M[(y,p)][2] for p in PER if M[(y,p)][2]), "")}）</td>'
                   + ''.join(cell(M[(y, p)], k) for p in PER) + '</tr>' for y in years)
def diff_table():
    out = ''
    for y in years:
        out += f'<tr><td>{y}年</td>'
        for p in PER:
            r = M[(y, p)]
            if r[2] is None:
                out += '<td class="n small">まだ</td>'
            else:
                d = r[4] - r[5]
                out += f'<td class="n {cls(d)}">{d*100:+.1f}pt</td>'
        out += '</tr>'
    return out
detail = ''.join(f'<tr><td>{r[0]}年</td><td>{r[1]}</td><td class="n">{r[2]}</td><td class="n">{r[3]}</td>'
                 f'<td class="n {cls(r[4])}">{pct(r[4])}</td><td class="n {cls(r[5])}">{pct(r[5])}</td><td class="n">{r[6]:,}</td></tr>'
                 for r in done)

# 1年後の棒グラフ（ポートフォリオとTOPIX）
one = [M[(y, '1年後')] for y in years if M[(y, '1年後')][2]]
W, Hh, pl, pb, pt = 640, 260, 48, 34, 16
lo, hi = -0.3, 0.3
def Y(v):
    return pt + (hi - v) / (hi - lo) * (Hh - pb - pt)
gw = (W - pl - 10) / len(one)
el = []
for g in (-.3, -.2, -.1, 0, .1, .2, .3):
    el.append(f'<line x1="{pl}" x2="{W-10}" y1="{Y(g):.1f}" y2="{Y(g):.1f}" stroke="var(--line)" stroke-width="{1.4 if g==0 else .7}"/>'
              f'<text x="{pl-6}" y="{Y(g)+4:.1f}" text-anchor="end" font-size="11" fill="var(--ink-3)" font-family="IBM Plex Mono,monospace">{g*100:+.0f}%</text>')
for i, r in enumerate(one):
    for j, (v, col) in enumerate([(r[4], 'var(--brass)'), (r[5], 'var(--slate)')]):
        x = pl + i * gw + gw * 0.18 + j * gw * 0.33
        y0, y1 = sorted([Y(0), Y(max(lo, min(hi, v)))])
        ty = (Y(v) - 5) if v >= 0 else (Y(v) + 14)
        el.append(f'<rect x="{x:.1f}" y="{y0:.1f}" width="{gw*0.3:.1f}" height="{y1-y0:.1f}" fill="{col}"/>'
                  f'<text x="{x+gw*0.15:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="10.5" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{v*100:+.0f}%</text>')
    el.append(f'<text x="{pl+i*gw+gw/2:.1f}" y="{Hh-8}" text-anchor="middle" font-size="12" fill="var(--ink-2)">{r[0]}年起点</text>')
svg = f'<svg viewBox="0 0 {W} {Hh}" width="100%" role="img" aria-label="1年後の騰落率">{"".join(el)}</svg>'

page = f'''<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ストップ高を全部同じ金額で買い続けたら</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <div class="eyebrow">仮説検証等 ／ 一見良さそうでダメな戦術 ／ 2026-12-20 ／ 自動更新なし</div>
  <h1>ストップ高を全部同じ金額で買い続けたら</h1>
  <p class="sub">引け張り付きのストップ高になった株を条件なしで全部買い、保有銘柄がいつも同じ金額になるよう揃え直し続けた場合の成績。2021〜2025年の各年初を起点に、3ヶ月後・半年後・1年後・2年後を出しました。<b>{len(done)}通りすべてでTOPIXに負けた。</b>プラスで終わったのは{plus}通り。</p>
  <div class="cards">
    <div class="card" style="--c:var(--neg)"><div class="lbl">TOPIXに負けた<br>組み合わせ</div><div class="big">{lose}/{len(done)}</div><div class="foot">起点5通り×期間4通り（未到来1）</div></div>
    <div class="card" style="--c:var(--brass)"><div class="lbl">2023年起点<br>1年後</div><div class="big">{pct(M[(2023,"1年後")][4])}</div><div class="foot">TOPIX {pct(M[(2023,"1年後")][5])}</div></div>
    <div class="card" style="--c:var(--brass)"><div class="lbl">2024年起点<br>1年後</div><div class="big">{pct(M[(2024,"1年後")][4])}</div><div class="foot">TOPIX {pct(M[(2024,"1年後")][5])}</div></div>
    <div class="card" style="--c:var(--brass)"><div class="lbl">2021年起点<br>2年後</div><div class="big">{pct(M[(2021,"2年後")][4])}</div><div class="foot">TOPIX {pct(M[(2021,"2年後")][5])}</div></div>
  </div>
</header>

<section>
  <h2><span class="n">01</span>問いと答え</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-20</p>
  <blockquote class="req">ストップ高になったやつを無条件に自分のポートフォリオの中で全部の株式を同じ割合だけ持つように買い続けた場合の成績について2023年起点、2022年起点、2023年起点、2024年起点、2021年から2025年起点の1年後、半年後、3ヶ月後、2年後、それぞれのパフォーマンスを出して</blockquote>
  <p class="lead">どの起点・どの期間でもTOPIXを下回りました。TOPIXが上がった年でもマイナスのことが多く、下げた年（2022年起点・2025年起点の3ヶ月）はTOPIXより大きく下げています。</p>
  <p class="small"><span class="badge m">本人が選んだルール</span>引け張り付きのストップ高すべて（決算などの条件なし）を、<b>S高の翌営業日以降で初めて値幅上限より下で寄った日の始値</b>で買う ／ <b>売らずに、新しく買うたびに全保有を同じ金額に揃え直す</b> ／ TOPIXと比較</p>
  <p class="small"><span class="badge i">AIの解釈</span>起点は依頼文の「2023年起点」の重複を「2021〜2025年」と読みました。各年の最初の営業日の時点では現金で、最初に買うまでは増減0。同じ銘柄が保有中に再びストップ高しても買い増さない。</p>
</section>

<section>
  <h2><span class="n">02</span>ポートフォリオの騰落率</h2>
  <div class="scroll"><table><thead>{head}</thead><tbody>{table(4)}</tbody></table></div>
  <h3>同じ期間のTOPIX（1306）</h3>
  <div class="scroll"><table><thead>{head}</thead><tbody>{table(5)}</tbody></table></div>
  <h3>TOPIXとの差</h3>
  <div class="scroll"><table><thead>{head}</thead><tbody>{diff_table()}</tbody></table></div>
</section>

<section>
  <h2><span class="n">03</span>1年後の比較</h2>
  <figure>{svg}
  <figcaption><span class="tag" style="background:var(--brass)"></span>ストップ高全部買い　<span class="tag" style="background:var(--slate)"></span>TOPIX（1306）</figcaption></figure>
</section>

<section>
  <h2><span class="n">04</span>明細</h2>
  <div class="scroll"><table><thead><tr><th>起点</th><th>期間</th><th>起点日</th><th>期末日</th><th>ポートフォリオ</th><th>TOPIX</th><th>買った銘柄数</th></tr></thead><tbody>{detail}</tbody></table></div>
</section>

<section>
  <h2><span class="n">05</span>数え方</h2>
  <ol>
    <li>ストップ高：Yahoo Finance 日足を分割前の値段に戻し、終値＝高値で前日終値からの上げ幅が制限値幅（または値幅拡大後の2倍）に一致した日。ETF等を除く東証の個別株。判定は「決算でストップ高した株の2ヶ月後」と同じ（<code>kensho_kessanstop/detect.py</code>）。</li>
    <li>買い：ストップ高が起点〜期末の間にあり、買う日（初めて上限より下で寄った日）が期末までに来た銘柄。買う日の始値で、手持ちの全銘柄を含めて同じ金額に揃え直す（その日に売買のない銘柄は直近の終値で評価）。</li>
    <li>期末：起点から暦でNヶ月後の同じ日付、休みなら直前の営業日の終値で評価。</li>
    <li>TOPIX：TOPIX連動ETF（1306）の起点日の始値から期末日の終値まで。</li>
    <li>配当・手数料・税金・揃え直しの売買コストは含めない（含めればさらに悪くなる）。</li>
  </ol>
</section>

<section>
  <h2><span class="n">06</span>限界</h2>
  <ul>
    <li><b>上場廃止になった銘柄は入っていない</b>（Yahooに日足が無い）。抜けた分、結果は実際より良く出ている可能性がある。</li>
    <li>負けた理由が「ストップ高だから」なのか「小型株を同じ金額で持ったから」なのかは分けていない。分けるには全銘柄を同じ金額で持った場合との比較が要る（未測定）。</li>
    <li>計算の確認は、1銘柄だけ買った場合にその株の値動きと一致することのみ。</li>
  </ul>
</section>

<footer>
  集計：Claude（2026-12-20）。株価：Yahoo Finance 日足。スクリプトはリポジトリの <code>kensho_stophighall/</code>（backtest.py → results.json → build_page.py）。
</footer>
</div>
</body>
</html>
'''
open(os.path.join(ROOT, 'docs', 'kensho_stophighall.html'), 'w', encoding='utf-8').write(page)
print('wrote docs/kensho_stophighall.html', len(page))
