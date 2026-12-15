"""results.json から docs/kensho_topixout.html を作る。使い方: python kensho_topixout/build_page.py"""
import html as H_, json, os, statistics as st
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
R = json.load(open(os.path.join(H, 'results.json'), encoding='utf-8'))
CSS = open(os.path.join(H, 'style.css'), encoding='utf-8').read()
TO, TC = 4137.12, 3785.84            # TOPIX 9/1始値・12/15終値（株探）
TP = (1 - TC / TO) * 100
N = len(R); net = [r['net'] for r in R]; g = [r['g'] for r in R]
s = lambda v: f'{v:+.2f}%'
cl = lambda v: 'pos' if v > 0 else 'neg'
win = sum(v > 0 for v in net); beat = sum(v > TP for v in g)
q = st.quantiles(net, n=4); qg = st.quantiles(g, n=4)
D, F = st.mean(r['d'] for r in R), st.mean(r['f'] for r in R)
full = [r['g'] - r['d'] - r['f'] for r in R]
print(N, st.mean(net), st.median(net), win, 'beat', beat, TP)

# 分布
edges = list(range(-40, 41, 10))
lab = ['-40%未満'] + [f'{a:+d}〜{a+10:+d}%'.replace('+0', '0') for a in edges[:-1]] + ['+40%以上']
cnt = [0] * len(lab)
for v in net:
    cnt[0 if v < -40 else len(lab) - 1 if v >= 40 else int((v + 40) // 10) + 1] += 1
assert sum(cnt) == N
rh, pl, W = 27, 104, 640; m = max(cnt)
svg = ''.join(
    f'<text x="{pl-8}" y="{i*rh+18}" text-anchor="end" font-size="12" fill="var(--ink-2)">{l}</text>'
    f'<rect x="{pl}" y="{i*rh+5}" width="{(W-pl-60)*c/m:.1f}" height="18" fill="var({"--neg" if i < 5 else "--pos"})"/>'
    f'<text x="{pl+(W-pl-60)*c/m+7:.1f}" y="{i*rh+18}" font-size="12" fill="var(--ink-2)">{c}銘柄</text>'
    for i, (l, c) in enumerate(zip(lab, cnt)))
svg = f'<svg viewBox="0 0 {W} {rh*len(lab)+4}" width="100%" style="max-width:760px" role="img" aria-label="差引後の利益の分布">{svg}</svg>'
row = lambda r: (f'<tr><td><a href="https://kabutan.jp/stock/?code={r["c"]}" target="_blank" rel="noopener">{r["c"]} {H_.escape(r["n"])}</a></td>'
                 f'<td class="n">{r["o"]:,.1f}</td><td class="n">{r["x"]:,.1f}{"※" if r["e"] != "2026-12-15" else ""}</td>'
                 f'<td class="n {cl(r["g"])}">{r["g"]:+.1f}%</td><td class="n">{r["d"]:.2f}%</td><td class="n {cl(r["net"])}">{r["net"]:+.1f}%</td></tr>')
TH = '<tr><th>銘柄</th><th>9/1始値</th><th>12/15終値</th><th>株価だけの利益</th><th>配当</th><th>差引後の利益</th></tr>'
html = f'''<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TOPIX除外銘柄を9/1にショートしたら</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{CSS}
.find{{width:100%;max-width:320px;padding:9px 12px;font:inherit;font-size:14px;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:3px}}
.tall{{max-height:70vh;overflow:auto}} .tall th{{position:sticky;top:0;z-index:1}}
</style></head><body><div class="wrap">
<header class="top">
  <div class="eyebrow">仮説検証等 ／ 2026-12-15 ／ 自動更新なし</div>
  <h1>TOPIX除外銘柄を9/1にショートしたら</h1>
  <p class="sub">2026年10月のTOPIX定期入替で除外が決まった銘柄のうち、貸借銘柄{N}銘柄を9/1の始値で同じ金額ずつ売り、12/15の終値で評価しました。<b>配当と貸株料を引いた利益は平均{s(st.mean(net))}、中央値{s(st.median(net))}。ただしTOPIXはそれ以上に下がっており、除外銘柄だから下がったとは言えない。</b></p>
  <div class="cards">
    <div class="card" style="--c:var(--brass)"><div class="lbl">差引後の利益<br>平均</div><div class="big">{s(st.mean(net))}</div><div class="foot">n={N}</div></div>
    <div class="card" style="--c:var(--teal)"><div class="lbl">差引後の利益<br>中央値</div><div class="big">{s(st.median(net))}</div><div class="foot">半分の銘柄は {q[0]:+.1f}〜{q[2]:+.1f}%</div></div>
    <div class="card" style="--c:var(--pos)"><div class="lbl">利益が出た<br>銘柄の割合</div><div class="big">{win/N*100:.1f}%</div><div class="foot">{win}銘柄 ／ 損失{N-win}銘柄</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">TOPIXを売った場合<br>（株価だけ）</div><div class="big">{s(TP)}</div><div class="foot">除外銘柄は株価だけで{s(st.mean(g))}</div></div>
  </div>
</header>
<section>
  <h2><span class="n">01</span>問いと答え</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-15</p>
  <blockquote class="req">今年トピックスから除外されたやつを、除外が確定した日が多分8月31日かな。その日にショートした時に平均的にどのくらいの利益が現在までで得られてるかっていうのを検証してほしい。中央値も調べて。</blockquote>
  <p class="small"><span class="badge m">本人が指定した条件</span>9/1始値で売る ／ 貸借銘柄だけ ／ 配当と貸株料を引く</p>
  <div class="scroll"><table><thead><tr><th>9/1始値 → 12/15終値</th><th>平均</th><th>中央値</th><th>真ん中の半分の銘柄</th></tr></thead><tbody>
  <tr><td>株価の値動きだけ</td><td class="n pos">{s(st.mean(g))}</td><td class="n pos">{s(st.median(g))}</td><td class="n">{qg[0]:+.1f}〜{qg[2]:+.1f}%</td></tr>
  <tr class="hl"><td><b>配当と貸株料を引いた後</b></td><td class="n pos">{s(st.mean(net))}</td><td class="n pos">{s(st.median(net))}</td><td class="n">{q[0]:+.1f}〜{q[2]:+.1f}%</td></tr>
  <tr><td>参考：TOPIXを売った場合（株価だけ）</td><td class="n pos">{s(TP)}</td><td class="n">—</td><td class="n">—</td></tr>
  </tbody></table></div>
  <p class="lead">同じ期間にTOPIXは{TO:,.2f}から{TC:,.2f}へ下がりました。株価だけで比べて、TOPIXより大きく下がった除外銘柄は{N}銘柄中{beat}銘柄（{beat/N*100:.1f}%）です。</p>
  <div class="note"><strong>除外が確定したのは8/31ではなく10/7。</strong>8/31は判定に使う「基準日」で、除外銘柄は10/7の引け後に公表されました。9/1の売りは、公表前に除外銘柄を全部当てていた場合の成績です。推計で選んでいれば数字は変わります。</div>
</section>
<section>
  <h2><span class="n">02</span>利益の分布</h2>
  <p class="lead">多くの銘柄は小さな利益か損失に収まる一方、売りが倍以上に踏み上げられた銘柄もあります。</p>
  <figure style="margin:18px 0">{svg}<figcaption class="small">配当と貸株料を引いた後の利益ごとの銘柄数。青が利益、赤が損失。</figcaption></figure>
  <h3>利益が大きかった10銘柄</h3><div class="scroll"><table><thead>{TH}</thead><tbody>{"".join(map(row, R[:10]))}</tbody></table></div>
  <h3>損失が大きかった10銘柄</h3><div class="scroll"><table><thead>{TH}</thead><tbody>{"".join(map(row, R[:-11:-1]))}</tbody></table></div>
</section>
<section>
  <h2><span class="n">03</span>全{N}銘柄</h2>
  <p><input class="find" id="q" type="search" placeholder="コード・銘柄名で絞り込む" aria-label="コード・銘柄名で絞り込む"></p>
  <div class="scroll tall"><table><thead>{TH}</thead><tbody id="all">{"".join(map(row, R))}</tbody></table></div>
  <p class="small">差引後の利益が大きい順。株価は分割調整後。※は上場廃止のため、最後に取れた株価で決済した扱い（新光商事は10/29、デジタルハーツホールディングスは12/9）。</p>
</section>
<section>
  <h2><span class="n">04</span>数え方</h2>
  <ol>
    <li>対象：JPX総研が10/7に公表した<a href="https://www.jpx.co.jp/markets/indices/topix/index.html" target="_blank" rel="noopener">選定結果</a>の「移行措置銘柄」683銘柄のうち、9/1時点で貸借銘柄だった{N}銘柄。移行措置銘柄は一度に外れるのではなく、10/30から8段階でウエイトが下がります。</li>
    <li>貸借銘柄かどうか：9/1の一覧が手に入らなかったため、<a href="https://www.jpx.co.jp/listing/others/margin/index.html" target="_blank" rel="noopener">JPXの12/1の一覧</a>を選定・取消の履歴で9/1時点に戻しました。</li>
    <li>配当：9/2〜12/15に権利落ちした分。平均で株価の{D:.2f}%。</li>
    <li>株価と配当：Yahoo Finance。9/1の始値は株探とも照合。TOPIXは株探。</li>
  </ol>
  <p class="small"><span class="badge i">AIが置いた仮定</span>貸株料は年1.15%（期間中の平均{F:.2f}%）。売り方が払う配当は税相当分を引いた84.685%。配当を全額払う計算でも平均{s(st.mean(full))}・中央値{s(st.median(full))}。</p>
</section>
<section>
  <h2><span class="n">05</span>限界</h2>
  <ul>
    <li>逆日歩と売買手数料は引いていません。</li>
    <li>貸借銘柄でも新規売りが止まっていた銘柄（神戸電鉄、ハイマックス、アサンテなど）を含みます。実際には売れなかった銘柄があり、利益はこれより下がる可能性があります。</li>
    <li>1回の入替、約3か月半だけの結果です。ほかの年や相場でも同じになるとは言えません。</li>
    <li>TOPIXとの比較は株価だけで、業種や会社の規模の違いは調整していません。</li>
  </ul>
</section>
<footer>集計：Claude（2026-12-15）。スクリプトとデータはリポジトリの <code>kensho_topixout/</code>（analyze.py → build_page.py）。</footer>
</div>
<script>
const rows=[...document.querySelectorAll('#all tr')];
document.getElementById('q').addEventListener('input',e=>{{const k=e.target.value.normalize('NFKC').toLowerCase().trim();rows.forEach(r=>r.hidden=!r.cells[0].textContent.normalize('NFKC').toLowerCase().includes(k));}});
</script>
</body></html>
'''
open(os.path.join(ROOT, 'docs', 'kensho_topixout.html'), 'w', encoding='utf-8').write(html)
