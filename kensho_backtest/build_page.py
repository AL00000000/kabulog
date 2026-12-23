# -*- coding: utf-8 -*-
"""バックテスト試行錯誤（A案・B案・C案）のまとめページを作る。
tab_data.json は export_tab.py 相当の計算結果（起点ごとの成績と、2010年からの週次の資産推移）。"""
import json, re
from pathlib import Path
B = Path(__file__).parent
D = json.load(open(B/'tab_data.json'))
css = re.search(r'<style>(.*?)</style>', open(B.parent/'docs'/'kensho_stoploss.html', encoding='utf-8').read(), re.S).group(1)
css = css.split('/* ---- 持ち続けとの比で塗り分け')[0] + css[css.find('/* ---- 表：左端'):] if '/* ---- 表：左端' in css else css
rows = D['rows']
def pct(x): return f'{x*100:+.0f}%'
def pt(x):
    v = x*100; cls = 'pos' if v > 0.5 else ('neg' if v < -0.5 else '')
    return f'<td class="n {cls}">{v:+.0f}</td>'
def table(key, tkey, mdd):
    h = '<div class="scroll"><table><thead><tr><th>起点（各年の最初の営業日から2年）</th><th>戦略</th><th>TOPIX</th><th>対TOPIX（pt）</th><th>最大の下落</th></tr></thead><tbody>'
    for r in rows:
        h += f'<tr><td>{r["y"]}年</td><td class="n">{pct(r[key])}</td><td class="n">{pct(r[tkey])}</td>{pt(r[key]-r[tkey])}<td class="n">{r[mdd]*100:.0f}%</td></tr>'
    return h + '</tbody></table></div>'
def summary(key, tkey):
    x = [r[key]-r[tkey] for r in rows]
    return sum(x)/len(x)*100, sum(v > 0 for v in x), min(x)*100
sa, sc, sb = summary('a','a_t'), summary('c','t'), summary('b','b_t')
cur = D['curve']
last = {k: cur[k][-1] for k in ['A1','C1','B','TOPIX','N225']}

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
:root{{--s1:#257de0;--s2:#f47230;--ctx:#8a8f98}}
:root[data-theme="dark"]{{--s1:#338ced;--s2:#e76624;--ctx:#7787a5}}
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
 <div class="card" style="--c:var(--s1)"><div class="lbl">C-1 急落時だけ優良株の押し目を買う<br>16起点の平均（対TOPIX）</div><div class="big">+{sc[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {sc[1]}/16・最悪 {sc[2]:+.0f}pt</div></div>
 <div class="card" style="--c:var(--s2)"><div class="lbl">A-1 上場来高値の大型株を買い増す<br>16起点の平均（対TOPIX）</div><div class="big">+{sa[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {sa[1]}/16・最悪 {sa[2]:+.0f}pt</div></div>
 <div class="card"><div class="lbl">A-1を3割・C-1を7割<br>16起点の平均（対TOPIX）</div><div class="big">+{sb[0]:.1f}<span style="font-size:16px">pt</span></div><div class="foot">勝ち {sb[1]}/16・最悪 {sb[2]:+.0f}pt</div></div>
 <div class="card" style="--c:var(--brass)"><div class="lbl">2010年1月から通しで持った場合<br>C-1 ／ TOPIX ／ 日経平均</div><div class="big">{(last["C1"]-1)*100:+.0f}<span style="font-size:16px">%</span></div><div class="foot">TOPIX {(last["TOPIX"]-1)*100:+.0f}% ・日経 {(last["N225"]-1)*100:+.0f}%</div></div>
</div>
</header>

<section>
<h2><span class="n">00</span>測り方</h2>
<ul>
<li><strong>データ</strong>：Yahooの日足（東証の約3,900銘柄、分割調整済み）。<b>上場廃止した銘柄は入っていない</b>（結果は良く出る方向にずれる）。配当は入れていない。</li>
<li><strong>起点</strong>：2010〜2025年の各年の最初の営業日から2年間（2025年起点は2026-12-22まで）。2010年代の10起点と2020年代の6起点の両方で勝つかを見た。</li>
<li><strong>コスト</strong>：売買手数料0、信用の買方金利は年2.8%を、総資産の100%を超えて持っている分にかける（本人の指示）。</li>
<li><strong>比べる相手</strong>：TOPIXは1306（ETF）の終値。「TOPIXを1.3倍で持つだけ」（金利込み）は平均+2.2pt・9/16勝なので、これを大きく上回るかで判定した。</li>
<li><strong>約定</strong>：合図の出た日の終値で売買（B案は翌日の寄り）。</li>
</ul>
</section>

<section>
<h2><span class="n">01</span>2010年から通しで持った場合</h2>
<p class="lead">週末ごとの資産（2010年1月=1）。目盛りは対数。グラフにカーソルを当てると各時点の値が出る。</p>
<div class="chart" id="chart"><div class="tip" id="tip"></div></div>
<div class="keys"><span><i style="background:var(--s1)"></i>C-1</span><span><i style="background:var(--s2)"></i>A-1</span><span><i style="background:var(--ctx)"></i>TOPIX</span><span><i style="background:var(--ctx);opacity:.55;border-top:1px dashed var(--ctx);height:0"></i>日経平均（点線）</span></div>
<p class="small">年末の値：C-1 {last["C1"]:.2f}倍、A-1 {last["A1"]:.2f}倍、A-1を3割・C-1を7割 {last["B"]:.2f}倍、TOPIX {last["TOPIX"]:.2f}倍、日経平均 {last["N225"]:.2f}倍。</p>
</section>

<section>
<h2><span class="n">02</span>C-1：TOPIXが急落したときだけ、優良株の押し目を買う</h2>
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
<h2><span class="n">03</span>A-1：上場来高値の大型株を1%ずつ買い増す</h2>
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
<h2><span class="n">04</span>A-1とC-1を組み合わせる</h2>
<p class="lead">毎月、A-1を3割・C-1を7割に戻す形で、16起点の平均+{sb[0]:.1f}pt（{sb[1]}/16勝、最悪{sb[2]:+.0f}pt）。半々だと+16.0pt（13/16勝、最悪−19pt）、A-1を7割にすると+14.8pt（10/16勝）。A-1が負けた2018年・2021年の起点をC-1が補うが、C-1だけ（最悪−5pt）より安定はしない。</p>
{table('b','b_t','b_mdd')}
<p class="small">この表のA-1は起点の日から測っている（02・03の表とは測り始めが違う）。</p>
</section>

<section>
<h2><span class="n">05</span>小さいが安定して効いたもの（TOPIXの比率を上げ下げする形）</h2>
<div class="scroll"><table><thead><tr><th>ルール</th><th>16起点の平均（対TOPIX）</th><th>勝ち</th><th>最悪</th></tr></thead><tbody>
<tr><td>TOPIXが250日高値から−15%以上なら130%、25日線を上回ったら100%に戻す</td><td class="n pos">+4.2</td><td class="n">15/16</td><td class="n">−0.4</td></tr>
<tr><td>株メモ「暴落時のリバウンドが3日続いたらイケイケで買う」：TOPIXが−10%下げた後に3日続伸したら20日間130%</td><td class="n pos">+3.7</td><td class="n">13/16</td><td class="n"></td></tr>
</tbody></table></div>
<p class="small">どちらもC-1と同じく「市場全体が大きく下げたときに多く持つ」形。</p>
</section>

<section>
<h2><span class="n">06</span>効かなかったもの</h2>
<ul>
<li><strong>B案（強い業種を持つ）</strong>：33業種の騰落率上位を月1回入れ替える形。2021〜25年の起点では勝ったが、2010〜19年の起点ではほぼ全形で負けた。200日線・100日線・120日騰落率で現金にする条件を足しても直らなかった。</li>
<li><strong>株メモ「ジワ下げのときは買わない」「全面安の日は逃げる」「方向感のないボラ相場はポジションを落とす」</strong>：TOPIXの比率の上げ下げとして試して−1.5〜+1.4pt。</li>
<li><strong>株メモ「好材料で下げ始めたら売り」</strong>：窓開けの始値割れで近似してA-1に足すと、良くならない（+15.3→+8〜15pt）。株探の開示（決算短信・業績修正・増配・自社株買い・分割）で判定する版は、2021〜25年の5起点では+8.7→+13.8ptに上がったが、2021年からの通しは+169%→+83%に下がり、評価は割れる。</li>
<li><strong>信用買い残がN週連続で増えたら売り</strong>（株探の銘柄ごとの週次の買い残、2021年4月以降の696銘柄）：A-1に足すと5起点の平均は+11〜+26ptに上がるが、2021年からの通しは+101〜+223%（A-1は+169%）とNによってばらつく。銘柄ごとに見ると、連続で増えた後の株価はむしろやや強く、一部の大きな値上がりが平均を引き上げていた。C-1から除外すると+23.8→+18.8〜24.2pt。</li>
<li><strong>信用買い残がN週連続で減ったら売り</strong>：A-1が良くならない。C-1が買う急落時には連続で減っている銘柄が1件もなかった。</li>
</ul>
</section>

<footer>
集計：Claude（2026-12-23）。株価：Yahoo Finance 日足、開示・信用残：株探。スクリプトはリポジトリの <code>kensho_backtest/</code>（fetch.py → load.py で株価の表を作り、bt.py がA案、btb.py がB案、bc.py がC案の売買を計算。build_page.py がこのページを作る）。自動更新なし。過去のデータへの当てはめなので、同じ結果が今後も出るとは限らない。
</footer>
</div>
<script>
const C={json.dumps(cur)};
(function(){{
  const box=document.getElementById('chart'), tip=document.getElementById('tip');
  const W=900,H=380,L=52,R=74,T=12,Bm=28;
  const n=C.d.length, keys=[['C1','var(--s1)','C-1',''],['A1','var(--s2)','A-1',''],['TOPIX','var(--ctx)','TOPIX',''],['N225','var(--ctx)','日経','4 4']];
  let mx=0,mn=1e9; keys.forEach(k=>C[k[0]].forEach(v=>{{if(v>0){{mx=Math.max(mx,v);mn=Math.min(mn,v)}}}}));
  const lmin=Math.log(Math.min(mn,0.8)), lmax=Math.log(mx*1.05);
  const x=i=>L+(W-L-R)*i/(n-1), y=v=>T+(H-T-Bm)*(1-(Math.log(v)-lmin)/(lmax-lmin));
  let s=`<svg viewBox="0 0 ${{W}} ${{H}}" role="img" aria-label="2010年からの資産の推移"><g class="grid ax">`;
  [0.8,1,2,4,8,12].forEach(v=>{{if(Math.log(v)<lmin||Math.log(v)>lmax)return;s+=`<line x1="${{L}}" x2="${{W-R}}" y1="${{y(v)}}" y2="${{y(v)}}"/><text x="${{L-8}}" y="${{y(v)+4}}" text-anchor="end">${{v}}倍</text>`}});
  let py=null; C.d.forEach((d,i)=>{{const yr=d.slice(0,4); if(yr!==py&&(+yr)%2===0){{s+=`<text x="${{x(i)}}" y="${{H-8}}" text-anchor="middle">${{yr}}</text>`}} py=yr}});
  s+='</g>';
  keys.slice().reverse().forEach(k=>{{const p=C[k[0]].map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join('');
    s+=`<path d="${{p}}" fill="none" stroke="${{k[1]}}" stroke-width="2" stroke-dasharray="${{k[3]}}" stroke-linejoin="round" opacity="${{k[3]?0.75:1}}"/>`}});
  const ends=keys.map(k=>[k,y(C[k[0]][n-1])]).sort((a,b)=>a[1]-b[1]); for(let i=1;i<ends.length;i++) if(ends[i][1]-ends[i-1][1]<14) ends[i][1]=ends[i-1][1]+14;
  ends.forEach(([k,yy])=>{{s+=`<text class="lab" x="${{W-R+6}}" y="${{yy+4}}">${{k[2]}}</text>`}});
  s+=`<line id="cx" y1="${{T}}" y2="${{H-Bm}}" stroke="var(--ink-3)" stroke-width="1" visibility="hidden"/><rect x="${{L}}" y="${{T}}" width="${{W-L-R}}" height="${{H-T-Bm}}" fill="transparent" id="hit"/></svg>`;
  box.insertAdjacentHTML('afterbegin',s);
  const svg=box.querySelector('svg'), cx=svg.querySelector('#cx');
  function mv(ev){{const r=svg.getBoundingClientRect(); const px=(ev.clientX-r.left)*W/r.width; let i=Math.round((px-L)/(W-L-R)*(n-1)); i=Math.max(0,Math.min(n-1,i));
    cx.setAttribute('x1',x(i)); cx.setAttribute('x2',x(i)); cx.setAttribute('visibility','visible');
    tip.innerHTML='<b>'+C.d[i]+'</b><br>'+keys.map(k=>`<i style="background:${{k[1]}}"></i>${{k[2]}} ${{C[k[0]][i].toFixed(2)}}倍`).join('<br>');
    tip.style.display='block'; const bx=box.getBoundingClientRect(); let lx=ev.clientX-bx.left+14; if(lx>bx.width-150) lx-=170; tip.style.left=lx+'px'; tip.style.top='18px';}}
  svg.addEventListener('pointermove',mv); svg.addEventListener('pointerleave',()=>{{tip.style.display='none';cx.setAttribute('visibility','hidden')}});
}})();
</script>
</body>
</html>'''
open(B.parent/'docs'/'kensho_backtest.html','w',encoding='utf-8').write(html)
print('ok', len(html))
