# 新新高値の3年後(仮説検証ページ)。python kensho_shinshin3y/analyze.py → python kensho_shinshin3y/build_page.py
import json, re, statistics as st, html
from pathlib import Path
R = json.load(open('kensho_shinshin3y/results.json', encoding='utf-8'))['rows']
src = Path('docs/kensho_zouhai.html').read_text(encoding='utf-8')
head = src[:src.index('</style>')] + '</style>\n</head>\n'
head = re.sub(r'<title>.*?</title>', '<title>新新高値を3年持ったら</title>', head)
def stat(L):
    v = [x['ret'] for x in L]; t = [x['topix'] for x in L]; e = [a - b for a, b in zip(v, t)]
    return dict(n=len(v), mean=st.mean(v), med=st.median(v), up=sum(x > 0 for x in v) / len(v) * 100,
                tmean=st.mean(t), tmed=st.median(t), emean=st.mean(e), emed=st.median(e), beat=sum(x > 0 for x in e) / len(e) * 100)
pc = lambda x, d=1: f'<td class="n {"pos" if x > 0 else "neg" if x < 0 else ""}">{x:+.{d}f}%</td>'
pt = lambda x: f'<td class="n {"pos" if x > 0 else "neg" if x < 0 else ""}">{x:+.1f}</td>'
A = stat(R)
years = sorted({x['year'] for x in R})
trs = []
for y in years:
    s = stat([x for x in R if x['year'] == y])
    trs.append(f'<tr><td>{y}年{"（件数が少ない）" if s["n"] < 10 else ""}</td><td class="n">{s["n"]}</td>{pc(s["mean"])}{pc(s["med"])}<td class="n">{s["up"]:.0f}%</td>{pc(s["tmean"])}{pt(s["emean"])}{pt(s["emed"])}<td class="n">{s["beat"]:.0f}%</td></tr>')
trs.append(f'<tr class=hl><td><b>全体</b></td><td class="n">{A["n"]}</td>{pc(A["mean"])}{pc(A["med"])}<td class="n">{A["up"]:.0f}%</td>{pc(A["tmean"])}{pt(A["emean"])}{pt(A["emed"])}<td class="n">{A["beat"]:.0f}%</td></tr>')
fd = lambda d: f'{int(d[:4])}/{int(d[5:7])}/{int(d[8:])}'
det = ''.join(f'<tr><td class="l">{fd(x["day"])}</td><td class="l">{x["code"]} <a href="https://kabutan.jp/stock/chart?code={x["code"]}" target="_blank" rel="noopener">{html.escape(x["name"] or "")}</a></td><td class="n">{x["base"]:,.1f}</td><td class="n">{fd(x["end_day"])}</td><td class="n">{x["end"]:,.1f}</td>{pc(x["ret"])}{pc(x["topix"])}{pt(x["ret"] - x["topix"])}</tr>'
              for x in sorted(R, key=lambda x: x['day']))
body = f'''<body>
<div class="wrap">
<header class="top">
  <div class="eyebrow">仮説検証等 ／ 2026-12-17 ／ 自動更新なし</div>
  <h1>新新高値を3年持ったら</h1>
  <p class="sub">新新高値（前回の上場来高値から6か月以上空いた上場来高値）をつけた銘柄を、そのときから<b>ぴったり3年後</b>まで持っていたらどうなったか。2010〜2023年の{A["n"]}件を年ごとに集計しました。<b>平均ではプラスだが、同じ期間のTOPIXに負けている（超過は平均{A["emean"]:+.1f}ポイント、中央値{A["emed"]:+.1f}ポイント）。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--brass)"><div class="lbl">3年後の騰落率<br>単純平均</div><div class="big">{A["mean"]:+.1f}%</div><div class="foot">中央値 {A["med"]:+.1f}% ／ n={A["n"]}</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">同じ3年の<br>TOPIX（単純平均）</div><div class="big">{A["tmean"]:+.1f}%</div><div class="foot">中央値 {A["tmed"]:+.1f}%</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">TOPIXとの差<br>中央値</div><div class="big">{A["emed"]:+.1f}pt</div><div class="foot">平均 {A["emean"]:+.1f}pt</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">TOPIXを<br>上回った割合</div><div class="big">{A["beat"]:.0f}%</div><div class="foot">プラスだった割合 {A["up"]:.0f}%</div></div>
  </div>
</header>
<section>
  <h2><span class="n">01</span>問いと答え</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-17</p>
  <blockquote class="req">新高値タブ記載の銘柄について、2010年から現在までに表示された銘柄すべてを対象にし、表示してからぴったり3年後の株価を年ごとに平均を出して</blockquote>
  <p class="lead">3年後の騰落率は単純平均{A["mean"]:+.1f}%・中央値{A["med"]:+.1f}%でプラス。ただし同じ日から同じ3年間TOPIXを持っていた場合は単純平均{A["tmean"]:+.1f}%・中央値{A["tmed"]:+.1f}%で、TOPIXを上回ったのは{A["beat"]:.0f}%。中央値でもTOPIXに勝った年は2019年と2022年だけでした。新新高値をつけた銘柄を3年持つことに、市場より有利な点は見えません。</p>
  <p class="small"><span class="badge m">本人が選んだ条件</span>対象は新新高値タブの「6か月以上」。騰落率の起点は前回の上場来高値（抜いた価格）。3年後が休場日ならその日以降の最初の営業日。集計は単純平均・中央値・TOPIX（2026-12-17、選択肢から選択）。</p>
  <p class="small"><span class="badge i">AIの解釈</span>「新高値タブ」は2010年から記録のある「新新高値」タブと読みました（「新高値」タブは2026/6/23からしか記録が無い）。「株価の平均」は銘柄ごとに桁が違うので騰落率の平均にしました。同じ銘柄が何度も出たらその回数だけ数えています。</p>
</section>
<section>
  <h2><span class="n">02</span>年ごとの結果</h2>
  <p class="lead">年は新新高値をつけた年。3年経っていない2023/12/18以降の分は入っていません。</p>
  <div class="scroll"><table><thead><tr><th>新新高値の年</th><th>件数</th><th>3年後 単純平均</th><th>3年後 中央値</th><th>プラスの割合</th><th>TOPIX 単純平均</th><th>TOPIXとの差 平均(pt)</th><th>TOPIXとの差 中央値(pt)</th><th>TOPIXを上回った割合</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>
  <p class="small">TOPIXはTOPIX連動ETF（1306）の終値で代用し、新新高値の日の終値から同じ3年後の日まで。銘柄側もTOPIX側も配当は含まない。Yahooが1306の2015年の10分割を調整していなかったので、自前で割り戻しています。</p>
</section>
<section>
  <h2><span class="n">03</span>数え方と限界</h2>
  <ul>
    <li>新新高値：上場来高値（ザラ場の高値・同値は数えない）を更新し、ひとつ前の上場来高値が6か月以上前のもの。母集団は判定日より前20営業日の平均売買代金30億円以上。株ログ「新新高値」タブと同じ判定で、2010/1〜2026/6/22は後から再現した分。</li>
    <li><b>今も上場している銘柄だけ</b>で再現しているので、その後に上場廃止した銘柄は入っていない。倒産なども抜けるので、成績は良く出る側にずれます。</li>
    <li>起点の「前回の上場来高値」は、その日の終値など実際に買える値段より安いので、これも成績を良く見せる側。</li>
    <li>「上場来」はYahooの日足がある2000年以降の高値で判定。1989年のバブル期などにそれより高い値があった銘柄も含まれる（前回の高値が2000〜2001年の行は34件）。</li>
    <li>株価はYahoo Finance 日足（分割調整済み・配当調整なし）。2010〜2012年は件数が2〜7件で、その年の数字はほとんど当てになりません。</li>
  </ul>
</section>
<section>
  <h2><span class="n">04</span>全{A["n"]}件</h2>
  <details><summary>1件ずつの起点・3年後・TOPIXとの差を開く</summary>
  <div class="scroll"><table><thead><tr><th class="l">新新高値の日</th><th class="l">銘柄</th><th>起点（前回の上場来高値）</th><th>3年後の日</th><th>3年後の終値</th><th>騰落率</th><th>TOPIX</th><th>差(pt)</th></tr></thead><tbody>{det}</tbody></table></div>
  </details>
</section>
<footer>
  集計：Claude（2026-12-17）。株価：Yahoo Finance 日足。スクリプトとデータはリポジトリの <code>kensho_shinshin3y/</code>（analyze.py → build_page.py。results.json が1件ごとの計算結果）。
</footer>
</div>
</body>
</html>
'''
Path('docs/kensho_shinshin3y.html').write_text(head + body, encoding='utf-8')
print('ok', A)
