"""上場廃止の理由の内訳（JPXの上場廃止銘柄一覧 2017〜、2026-12-26取得）を docs/delisted_reasons.html に書く。"""
import json,collections,re
from pathlib import Path
B=Path(__file__).parent.parent
R=json.load(open(B/'docs/data_delisted/rows.json',encoding='utf-8'))
head=open(B/'docs/indices_yearly.html',encoding='utf-8').read().split('<body>')[0].replace('<title>指数ごとの1年の騰落率</title>','<title>上場廃止の理由の内訳</title>')
G=[('TOB等','TOB・MBOなど、現金で買い取られて廃止（プレミアムが付く型）'),('株式交換・合併','株式交換・合併・持株会社化（相手の会社の株に替わる）'),('悪い理由','悪い理由（上場維持基準の不適合・破産・民事再生・会社更生・虚偽記載・報告書の提出遅れ・内部管理体制の不備など）'),('申請（自主的）','会社が自分から申請')]
g=lambda c:'TOB等' if c.startswith('TOB等') else c
n=len(R); C=collections.Counter(g(r[5]) for r in R); S=collections.Counter(r[5] for r in R if r[5].startswith('TOB等'))
P=lambda a,b:f"{a/b*100:.0f}%" if b else '—'
def T(hd,rows): return "<div class='scroll'><table class='t'><tr>"+''.join(f"<th{' class=l' if i==0 else ''}>{h}</th>" for i,h in enumerate(hd))+"</tr>"+''.join("<tr>"+''.join(f"<td{' class=l' if i==0 else ''}>{c}</td>" for i,c in enumerate(r))+"</tr>" for r in rows)+"</table></div>"
h=head+"<body><div class='wrap'><header class='top'><div class='eyebrow'>DELISTING ・ 上場廃止の理由</div><h1>上場廃止の理由の内訳</h1><p class='sub'>上場廃止した株は、TOB・MBOのような「プレミアムが付く良い廃止」と、上場基準を満たさない・倒産のような「悪い廃止」の、どちらが多いか。JPX（日本取引所）の上場廃止銘柄一覧（東証の全市場・2017年〜、廃止の予定日が決まった分を含む）を、廃止の理由で分けて数えた。</p></header>"
h+=f"<section><h2>1. 全体（{n}件、2017年〜2027年の予定分まで）</h2>"
rows=[]
for k,lb in G:
    rows.append([f"<b>{lb}</b>",f"{C[k]}件",f"<b>{P(C[k],n)}</b>"])
    if k=='TOB等':
        for s,l2 in [('TOB等:他社','　うち他社による買収'),('TOB等:MBO','　うちMBO（経営陣による買収）'),('TOB等:親会社など','　うち親会社など（支配株主）による買収'),('TOB等:内訳不明（併合・売渡請求）','　うち内訳不明（2024年までの一覧は「株式の併合」「株式等売渡請求」とだけ書かれる。ほぼTOBの後の手続き）')]: rows.append([l2,f"{S[s]}件",P(S[s],n)])
h+=T(['区分','件数','割合'],rows)+"<p class='small'>「TOB等」は、公開買付け・株式の併合・株式等売渡請求で、株主が現金で買い取られて廃止になったもの。「悪い理由」は、上場維持基準への不適合・時価総額が所要額未満・債務超過・破産・民事再生・会社更生・有価証券報告書の虚偽記載・報告書の提出遅延・内部管理体制の不備・新規上場時の宣誓書違反など。</p></section>"
Y=collections.defaultdict(collections.Counter)
for r in R: Y[r[0][:4]][g(r[5])]+=1
h+="<section><h2>2. 年ごと</h2>"+T(['廃止の年','件数','TOB等','株式交換・合併','悪い理由','申請'],[[y+('※予定' if y=='2027' else '※途中・予定含む' if y=='2026' else ''),sum(Y[y].values()),f"{Y[y]['TOB等']}（{P(Y[y]['TOB等'],sum(Y[y].values()))}）",f"{Y[y]['株式交換・合併']}（{P(Y[y]['株式交換・合併'],sum(Y[y].values()))}）",f"{Y[y]['悪い理由']}（{P(Y[y]['悪い理由'],sum(Y[y].values()))}）",Y[y]['申請（自主的）']] for y in sorted(Y)])
h+="<p class='small'>2026年の一覧は12月15日更新の時点のもの。悪い理由は2017〜2025年は毎年2〜4件だけで、2026年は16件（多くは上場維持基準への不適合。基準を満たさない会社への猶予が終わった影響とみている【推論】）。</p></section>"
M=collections.defaultdict(collections.Counter)
for r in R: M[r[3]][g(r[5])]+=1
order=['プライム','スタンダード','グロース','第一部','第二部','マザーズ','JQスタンダード','JQグロース']
h+="<section><h2>3. 市場ごと</h2>"+T(['市場','件数','TOB等','株式交換・合併','悪い理由'],[[m,sum(M[m].values()),P(M[m]['TOB等'],sum(M[m].values())),P(M[m]['株式交換・合併'],sum(M[m].values())),P(M[m]['悪い理由'],sum(M[m].values()))] for m in order if m in M])
h+="<p class='small'>2022年4月の市場再編の前は第一部・第二部・マザーズ・JASDAQ。外国株（4件）は表から外した。小さい会社が多い市場ほど悪い理由が多いが、グロースでも9割近くは買収・統合。</p></section>"
bad=[r for r in R if r[5]=='悪い理由']
h+="<section><h2>4. 悪い理由で廃止になった会社の一覧</h2><details class='fold'><summary>"+f"{len(bad)}件を開く</summary>"+T(['廃止日','会社','コード','市場','理由'],[[r[0],r[1],r[2],r[3],r[4]] for r in sorted(bad)])+"</details></section>"
h+="""<section><h2>5. バックテストの読み方への影響</h2><ul class='small' style='line-height:1.9'>
<li>株ログのバックテストは、今も上場している株だけで計算していて、上場廃止した株は丸ごと抜けている。件数で見ると、抜けている株の大半（約64%）はTOB・MBOなどで、廃止の直前にプレミアムで株価が跳ねるので、その分は成績を<b>下に</b>ずらしている【推論】。</li>
<li>悪い理由の廃止は約6%と少ないが、1件の損は大きい（破産ならほぼ0円）。廃止の前の何年かも株価が下がり続けていることが多い。件数で負けていても、損の大きさでどこまで打ち消すかは、株価を入れて測らないと分からない。</li>
<li>株式交換・合併（約30%）は、相手の会社の株に替わるだけのことが多い。プレミアムが付く場合も、持株会社を作るだけの場合もある。</li>
<li>「業績が良い株を約3か月持つ」小型決算見買い跨がず売りのような案では、持っている間に悪い理由で廃止になる株はさらに少ないはずで、上場廃止株が抜けていることで成績はむしろ悪く見えている方に寄っている見込みが強い【推論】。</li>
<li>まだやっていないこと：2016年以前（この一覧に無い）、廃止の直前の株価を入れた検証。</li></ul></section>"""
h+="<footer class='note' style='margin-top:40px'>出どころ：JPX「上場廃止銘柄一覧」（www.jpx.co.jp、2017〜2026年のバックナンバー、2026-12-26に取得）。区分けはClaude（理由の文言から機械的に分類）。自動更新なし。</footer></div></body></html>"
open(B/'docs/delisted_reasons.html','w',encoding='utf-8').write(h); print('ok',n)
