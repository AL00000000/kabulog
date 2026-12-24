"""大発会（年の最初の取引日）は始値と終値のどちらが高いか → docs/seasonal_daihakkai.html
データ data/first.json：日経平均とREITのETFはYahooの日足、ほかの指数は始値＝株探の年足の始値、終値＝JPX月報（1月分）。"""
import json, re, pathlib, statistics as st
H = pathlib.Path(__file__).resolve().parent; DOCS = H.parent/'docs'
D = json.load(open(H/'data/first.json')); N = D['n225']
src = (DOCS/'seasonal_nenmatsu.html').read_text(encoding='utf8')
css = re.search(r'<style>.*?</style>', src, re.S).group(0).replace('</style>', '.barn{fill:var(--neg)}\n</style>')
f = lambda x, d=2: ('+' if x > 0 else '−' if x < 0 else '')+f'{abs(x):.{d}f}'
c = lambda x: f'<span class="{"pos" if x > 0 else "neg"}">{f(x)}</span>'
for r in N: r.update(y=int(r['d'][:4]), po=(r['o']/r['p']-1)*100, oc=(r['c']/r['o']-1)*100, pc=(r['c']/r['p']-1)*100, n1=(r['c1']/r['c']-1)*100, n4=(r['c4']/r['c']-1)*100)
def S(R):
    v = [r['oc'] for r in R]; return f"{sum(x > 0 for x in v)}/{len(v)}回", f(st.mean(v)), f(st.median(v)), f(st.mean([r['po'] for r in R]))
IX = {k: [dict(y=a[0], po=(a[2]/a[1]-1)*100, oc=(a[3]/a[2]-1)*100) for a in v] for k, v in D['idx'].items()}
A, B = [r for r in N if r['y'] <= 2015], [r for r in N if r['y'] >= 2016]
tr = lambda cells, cl='': f'<tr{cl}>'+''.join(f'<td>{x}</td>' for x in cells)+'</tr>'
T1 = ''.join(tr([a, b, *S(R)], ' class=hl' if h else '') for a, b, R, h in [
 ('日経平均', '2000〜26', N, 1), ('　前半', '2000〜15', A, 0), ('　後半', '2016〜26', B, 0),
 *[(n, p, IX[k], 0) for k, n, p in [('TOPIX','TOPIX','2016〜26'),('LARGE','大型株','2016〜26'),('MID','中型株','2016〜26'),('SMALL','小型株','2016〜26'),('G250','グロース250（旧マザーズ）','2016〜26'),('REIT','東証REIT','2016〜26'),('T2','東証二部','2016〜22'),('JQ','JASDAQ指数','2016〜22'),('JQS','JASDAQスタンダード','2016〜22'),('JQG','JASDAQグロース','2016〜22'),('JQ20','JASDAQ-TOP20','2016〜22'),('JSTOCK','J-Stock','2016〜22')]]])
T2 = ''.join(tr([r['y'], c(r['po']), c(r['oc']), c(r['pc']), c(r['n1']), c(r['n4'])]) for r in N[::-1])+tr(['平均', *[f(st.mean([r[k] for r in N])) for k in ('po','oc','pc','n1','n4')]], ' class=hl')
cols = [('TOPIX','TOPIX'),('LARGE','大型'),('MID','中型'),('SMALL','小型'),('G250','グロ250'),('REIT','REIT'),('T2','二部'),('JQ','JASDAQ')]
nk = {r['y']: r['oc'] for r in N}
T3 = ''.join(tr([y, c(nk[y]), *[next((c(a['oc']) for a in IX[k] if a['y'] == y), '—') for k, _ in cols]]) for y in range(2026, 2015, -1))
hi, lo = [r for r in N if r['po'] > 0], [r for r in N if r['po'] < 0]
up = lambda R: sum(r['oc'] > 0 for r in R)
b = D['base']; pct = lambda a, n: f'{a/n*100:.0f}%'
etf = D['reit_etf']; eu = sum(x[2] > x[1] for x in etf)
# 図：日経平均の始値→終値
W, y0, sc = 880, 130, 30; step = 830/len(N); g = ''
for v in (-3, -2, -1, 0, 1, 2, 3): g += f'<line x1="50" x2="880" y1="{y0-v*sc}" y2="{y0-v*sc}" class="{"ax" if v == 0 else "gr"}"/>'+(f'<text x="44" y="{y0-v*sc+4}" text-anchor="end">{f(v,0) if v else 0}%</text>' if v % 2 == 0 else '')
for i, r in enumerate(N):
    x = 50+i*step; h = abs(r['oc'])*sc
    g += f'<rect class="{"bar" if r["oc"] > 0 else "barn"}" x="{x+4:.1f}" width="{step-8:.1f}" y="{y0-h if r["oc"] > 0 else y0:.1f}" height="{h:.1f}"/>'
    if (r['y']-2000) % 5 == 0 or r['y'] == 2026 and False: g += f'<text x="{x+step/2:.1f}" y="250" text-anchor="middle">{r["y"]}</text>'
    t = f'{r["y"]}年（{int(r["d"][5:7])}/{int(r["d"][8:])}）：前年末→始値 {f(r["po"])}%、始値→終値 {f(r["oc"])}%'
    g += f'<rect class="hit" tabindex="0" x="{x:.1f}" y="20" width="{step:.1f}" height="215" data-t="{t}"><title>{t}</title></rect>'
m = lambda k, R=N: f(st.mean([r[k] for r in R]))
html = f'''<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>大発会：始値と終値のどちらが高いか</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap">
{css}</head><body><div class="wrap">
<p class="nav"><a href="./seasonal_nenmatsu.html">年末の売買</a><b>大発会の始値と終値</b></p>
<h1>大発会：始値と終値のどちらが高いか</h1>
<p class="sm">2026-12-24掲載・自動更新なし。大発会は、その年の最初の取引日。</p>
<div class="box"><b>結論</b><ul>
<li><b>どちらが高いとも言い切れない。</b>終値の方が高かったのは、日経平均で2000年以降 {S(N)[0]}、2016年以降は {S(B)[0]}。</li>
<li>2015年までは終値の方が高い年が多かった（{S(A)[0]}）が、最近は見えない。</li>
<li>東証REITは始値の方が高い寄り（終値が高かったのは {S(IX['REIT'])[0]}）。ただし偶然の範囲を出ない。</li>
<li>前年末→始値の上げも、2000〜15年は平均{f(st.mean([r['po'] for r in A]))}%あったが、2016年以降は{f(st.mean([r['po'] for r in B]))}%。大発会の後の上げも続いていない。</li></ul></div>

<h2>1. 指数ごとの結果</h2>
<div class="scroll"><table><thead><tr><th>指数</th><th>期間</th><th>終値の方が高い</th><th>始値→終値 平均%</th><th>同 中央値%</th><th>前年末→始値 平均%</th></tr></thead><tbody>{T1}</tbody></table></div>
<p class="sm">日経平均の普段の日は、終値の方が高い日が{pct(*b['up'])}。27回のうち18回以上（または9回以下）に偏ることは、五分五分でも約12%の確率で起きる。東証二部とジャスダックの指数は2022年4月で終わったので7回だけ。</p>

<h2>2. 日経平均：年ごとの始値→終値</h2>
<figure><svg viewBox="0 0 880 260" role="img" aria-label="大発会の日経平均の始値から終値までの騰落率、2000年から2026年">{g}</svg></figure>
<p id="tip">棒にカーソルを当てる（スマホは押す）と、その年の数字が出る。青＝終値の方が高い、赤＝始値の方が高い。</p>
<details><summary>年ごとの数字を表で見る</summary><div class="scroll tall"><table><thead><tr><th>年</th><th>前年末→始値%</th><th>始値→終値%</th><th>前年末→終値%</th><th>終値→翌日%</th><th>終値→4営業日後%</th></tr></thead><tbody>{T2}</tbody></table></div></details>

<h2>3. ほかの指数の年ごとの始値→終値（%）</h2>
<div class="scroll names9"><table><thead><tr><th>年</th><th>日経</th>{''.join(f'<th>{n}</th>' for _, n in cols)}</tr></thead><tbody>{T3}</tbody></table></div>

<h2>4. 高く始まった年は、さらに上がるのか</h2>
<div class="scroll"><table><thead><tr><th>日経平均（2000年以降）</th><th>大発会：終値の方が高い</th><th>普段の日</th></tr></thead><tbody>
{tr(['前年末より高く始まった', f'{up(hi)}/{len(hi)}回（{pct(up(hi), len(hi))}）', pct(*b['gapup'])])}{tr(['前年末より安く始まった', f'{up(lo)}/{len(lo)}回（{pct(up(lo), len(lo))}）', pct(*b['gapdn'])])}</tbody></table></div>
<p>数字の上では、始まった方向にさらに動く年が多い。ただし高く始まった年を2016年以降に絞ると{up([r for r in hi if r['y'] >= 2016])}/{len([r for r in hi if r['y'] >= 2016])}回。<b>結果を見た後で見つけた条件</b>なので、参考程度。</p>

<h2>5. 同じことを考える人がいたら</h2>
<ul>
<li><b>先回りの買い</b>：前年末→始値は平均{m('po')}%（2016年以降は{m('po', B)}%）。2000〜15年にあった上乗せは、最近は見えない。</li>
<li><b>その後の売り</b>：終値→翌日は{m('n1')}%、終値→4営業日後は{m('n4')}%。大発会の上げは続いていない。</li>
<li><b>知られている度合い</b>：高い。「ご祝儀相場」として<a href="https://jioinc.jp/investleaders/anomaly_goshugi/" target="_blank" rel="noopener">解説記事</a>があり、大納会の引けで買って大発会の寄り付きで売る手法を<a href="https://allabout.co.jp/gm/gc/436810/" target="_blank" rel="noopener">検証した記事</a>もある。Xの投稿は調べていない。</li></ul>

<h2>6. この検証の限界</h2>
<ul>
<li>大発会は年1回。ほかの指数は7〜11回しかなく、細かい優劣は決められない。</li>
<li>指数の始値は、まだ値が付いていない銘柄を前日の値段で計算するので、実際に買える値段とずれることがある。REITは連動ETF（1343）の株価でも確かめ、終値の方が高いのは{etf[0][0][:4]}年以降で{eu}/{len(etf)}回だった。</li>
<li>プライム・スタンダード・グロースの市場指数は、始値が手に入らず調べていない。</li>
<li>日経平均の1966〜88年は、始値が終値と同じ値で記録されていて使えない。1990年代は終値の方が高い年が5/10回で、上の集計（2000年から）には入れていない。</li></ul>
<p class="sm">出典：日経平均はYahoo Financeの日足。ほかの指数は、始値が株探の年足、終値がJPXの統計月報（各年1月分）。1年ごとの騰落率は<a href="./kensho_kekka.html">結果論ベース</a>の「3-2」にある。</p>
</div>
<script>
const tip=document.getElementById('tip');
document.querySelectorAll('.hit').forEach(r=>['pointerenter','focus','click'].forEach(e=>r.addEventListener(e,()=>{{tip.textContent=r.dataset.t}})));
</script></body></html>
'''
html = html.replace('@media(max-width:620px){', '@media(max-width:620px){.names9 th,.names9 td{padding:5px 1px!important;font-size:9.5px!important;letter-spacing:-.03em}', 1)
(DOCS/'seasonal_daihakkai.html').write_text(html, encoding='utf8', newline='\n')
