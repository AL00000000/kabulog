# -*- coding: utf-8 -*-
"""docs/kensho_half.html と docs/data_kensho_half/list.json を作る。half.py / half.py ext / market_margin.py のあとに実行。
銘柄別の信用(stock_margin.py の出力 cache_period/half_stock_margin.pkl)があれば、その節と列も出す。"""
import json, sys, datetime as D
import pandas as pd, numpy as np
from rates import load, rates, inf, R
A, E = load(); X = pd.read_pickle(R/"cache_period/half_events_ext.pkl"); X["dt"] = pd.to_datetime(X.d)
U = json.load(open(R/"kensho_size/data/universe.json", encoding="utf8"))
B = json.load(open(R/"cache_period/bars.json", encoding="utf8")); SH = json.load(open(R/"cache_period/shares.json", encoding="utf8"))
W = pd.read_csv(R/"docs/data_shinyo/weekly.csv", encoding="utf-8-sig"); f = lambda s: pd.to_numeric(s.astype(str).str.replace(",", "").str.replace("+", ""), errors="coerce")
W = pd.DataFrame(dict(w=pd.to_datetime(W.iloc[:, 0]), pl=f(W["評価損益率(%)"]), b=f(W["買残_株数(百万株)"]))).sort_values("w"); W["b4"] = (W.b/W.b.shift(4)-1)*100
X = pd.merge_asof(X.sort_values("dt"), W, left_on="dt", right_on="w", direction="forward", tolerance=pd.Timedelta("10D"))
sp = R/"cache_period/half_stock_margin.pkl"; SM = pd.read_pickle(sp) if sp.exists() else None
if SM is not None:
    SM["lv"] = pd.qcut(SM.spl, 3, labels=["大", "中", "小"]).astype(str)
    X = X.merge(SM[["c", "d", "lv", "sb4"]], on=["c", "d"], how="left")
def now(c):
    b, s = B.get(c), SH.get(c)
    if s and not s.get("n"): s = None
    if not b: return None, None
    tv = sum(x[1]*(x[2] or 0) for x in b[-20:] if x[1])/min(20, len(b))/1e8
    return (round(b[-1][1]*s["n"]/1e8) if s else None), round(tv, 1)
rows = []
nn = lambda v, k=1: None if v is None or pd.isna(v) else round(float(v), k)
for e in X.sort_values(["dt", "cap"], ascending=[False, False]).itertuples():
    cap, tv = now(e.c)
    u = None if pd.isna(e.t_full) else int(e.t_full)
    rows.append([e.d, e.c, U.get(e.c, {}).get("name", e.c), cap, tv, u, int(e.n_after), nn(e.pl), nn(e.b4)] + ([None if pd.isna(e.lv) else e.lv, nn(e.sb4)] if SM is not None else []))
o = R/"docs/data_kensho_half"; o.mkdir(exist_ok=True)
(o/"list.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
LAST = max(b[-1][0] for b in B.values() if b)
T = [("半年", 125), ("1年", 250), ("2年", 500), ("3年", 750), ("5年", 1250)]
p = lambda v: "—" if v is None else f'<span class="num">{int(v+.5)}%</span>'
def tab(head, items, hs=(125, 250, 750, 1250)):   # 高値回復だけ(本人の指示 2026-12-25)
    lab = dict((q, n) for n, q in T)
    h = f'<table><thead><tr><th class="l">{head}</th><th>件数</th>' + "".join(f"<th>{lab[q]}以内</th>" for q in hs) + "</tr></thead><tbody>"
    for n, z, t in items:
        r = rates(z); h += f'<tr><td class="l" title="{t}">{n}</td><td class="num">{r["n"]:,}</td>' + "".join(f"<td>{p(r[f'full{q}'])}</td>" for q in hs) + "</tr>"
    return h + "</tbody></table>"
r = rates(A)
main = '<table><thead><tr><th class="l">半値の日から</th><th>件数</th><th>元の高値を<br>回復</th></tr></thead><tbody>' + "".join(f'<tr><td class="l">{n}以内</td><td class="num">{r[f"n{q}"]:,}</td><td>{p(r[f"full{q}"])}</td></tr>' for n, q in T) + "</tbody></table>"
P = [("-20%より悪い", -99, -20), ("-15〜-20%", -20, -15), ("-10〜-15%", -15, -10), ("-10%より良い", -10, 99)]
cut = lambda z, a, b: z[(z.pl > a) & (z.pl <= b)]
Z = E[E.dt.dt.year != 2020]; m = E.b4 <= -5
t1 = tab("評価損益率", [(n, cut(E, a, b), "半値になった週の週末の値") for n, a, b in P])
t2 = tab("評価損益率", [(n, cut(Z, a, b), "2020年に半値になった件を除いた") for n, a, b in P])
t3 = tab("損益率と買い残", [(f"{n}・{l}", cut(E[x], a, b), "買い残(株数)が4週間で5%以上減ったか") for n, a, b in [("-15%より悪い", -99, -15), ("-10〜-15%", -15, -10)] for l, x in (("減った後", m), ("減っていない", ~m))])
t4 = tab("半値の日の状況", [("日経平均も1年高値から-20%以下", A[A.bdd <= -.2], "全面安"), ("日経平均は-10%以内", A[A.bdd > -.1], "その株だけが下げた"),
    ("高値前1年の上昇が1.5倍未満", A[A.run < 1.5], "高値の前250営業日の安値から高値まで"), ("高値前1年の上昇が5倍以上", A[A.run >= 5], "高値の前250営業日の安値から高値まで"),
    ("時価総額500億円未満", A[A.cap < 500], "半値の日の時価総額。2022年以前は概算"), ("時価総額500億円以上", A[A.cap >= 500], "半値の日の時価総額。2022年以前は概算")])
g = lambda z, k: rates(z)[k]
bad, good, bad2 = cut(E, -99, -20), cut(E, -10, 99), cut(Z, -99, -20)
old = E[(E.dt.dt.year == 2008) & (E.pl <= -20)]; pc = lambda z, q: f"{int(g(z, f'full{q}')+.5)}%"
lo = cut(E, -15, -10); lz = cut(Z, -99, -15)
key = f"""<li><b>「すぐ戻る」はほぼ2020年だけ</b>：損益率-20%より悪い週に半値になった株は、1年以内に{pc(bad,250)}が高値を回復した（-10%より良い週は{pc(good,250)}）。2020年を除くと{pc(bad2,250)}で、むしろ少ない。2008年は{pc(old,250)}。</li>
<li><b>3年で見ると、損が大きい週のほうが戻った</b>：{pc(bad,750)}対{pc(good,750)}。ただし2020年を除くと{pc(bad2,750)}対{pc(cut(Z,-10,99),750)}で、差は小さい。</li>
<li><b>「買い残が一気に減った直後」は、合う局面と合わない局面がある</b>：-10〜-15%の週では、減った後のほうが1年以内に高値を回復した（{pc(lo[lo.b4<=-5],250)}対{pc(lo[~(lo.b4<=-5)],250)}）。-15%より悪い週では、2020年を除くと{pc(lz[lz.b4<=-5],250)}対{pc(lz[~(lz.b4<=-5)],250)}で、減った後のほうが少ない（2008年の件が多い）。</li>"""
def stock_section():
    """銘柄別(推計)。2021-10以降だけ"""
    Y = pd.read_pickle(R/"cache_period/half_events_ext.pkl").merge(SM, on=["c", "d"]); q = pd.qcut(Y.spl, 3, labels=False); sh = Y.d.str[:7].isin(["2024-08", "2025-04"]); m = Y.sb4 <= -20
    c = lambda z: f"{int(rates(z)['full250']+.5)}%"; hs = (125, 250)
    a = tab("その銘柄の信用買いの損", [("大きい 1/3", Y[q == 0], "推計の評価損益率を3等分"), ("中くらい", Y[q == 1], ""), ("小さい 1/3", Y[q == 2], "")], hs)
    b = tab("その銘柄の買い残", [("4週で20%以上減った", Y[m], "株数"), ("減っていない", Y[~m], "4週の減り方が20%未満")], hs)
    d = tab("時期を分けると", [("2024年8月・2025年4月の急落／減った", Y[sh & m], ""), ("　同／減っていない", Y[sh & ~m], ""), ("それ以外の時期／減った", Y[~sh & m], "1年後まで追えるのは53件だけ"), ("　同／減っていない", Y[~sh & ~m], "")], hs)
    return f"""<div class="key"><ul><li><b>その銘柄の損が大きいほど戻りやすい、とは言えない</b>：1年以内の高値回復は、損が大きい1/3で{c(Y[q==0])}、小さい1/3で{c(Y[q==2])}。</li>
<li><b>買い残が20%以上減った銘柄は{c(Y[m])}、それ以外は{c(Y[~m])}</b>。ただし差の大部分は時期の違い：2024年8月と2025年4月の急落の中だけで比べると{c(Y[sh&m])}対{c(Y[sh&~m])}で、ほぼ同じ。</li>
<li>それ以外の時期は{c(Y[~sh&m])}対{c(Y[~sh&~m])}。減った側が53件と少なく、差があるとは断定できない。</li></ul></div>{a}{b}{d}
<p class="note">2021年10月以降の{len(Y):,}件。銘柄ごとの信用残の金額は2026年9月28日より前は公表されておらず、実際の損益率を出せないので、週次の買い残と株価からの<b>推計</b>。実際の値と45銘柄で比べると水準が約15ptずれ、損を小さく見積もる。このため順番（3等分）だけを使う。</p>"""
def sector():
    """商社・海運の2020年以降の最大下落率(直近250営業日の最高終値から)。本人の依頼 2026-12-25"""
    import pickle
    C = pickle.load(open(R/"cache_period/ma25b_panel.pkl", "rb"))[0]
    ym = lambda t: f"{t:%y-%m}"; h = ""
    for g, cs in (("商社", "8015 8002 2768 8031 8053 8058 8001"), ("海運", "9107 9110 9104 9101 9119")):
        L = []
        for c in cs.split():
            s = C[c].dropna(); d = {x[0]: x[1] for x in B[c]}; l = str(s.index[-1].date()); k = s.iloc[-1]/d[l]
            s = pd.concat([s, pd.Series({pd.Timestamp(a): v*k for a, v in d.items() if a > l and v})])
            dd = (s/s.rolling(250, min_periods=250).max()-1)["2020":]; t = dd.idxmin(); hi = s[:t].iloc[-250:].idxmax(); rec = s[t:][s[t:] >= s[hi]]
            y = {n: dd[str(n)].min()*100 for n in range(2020, dd.index[-1].year+1)}
            L.append((dd.min()*100, c, hi, t, rec.index[0] if len(rec) else None, dd.iloc[-1]*100, y))
        for v, c, hi, t, rc, cur, y in sorted(L):
            cap, tv = now(c); big = f"{cap/1e4:.1f}兆" if cap >= 1e4 else f"{cap:,}"
            tip = "年ごとの最大：" + "、".join(f"{n}年 {q:.0f}%" for n, q in y.items())
            h += (f'<tr><td class="l">{g}</td><td class="l" title="{U[c]["name"]}（{c}）"><a href="https://kabutan.jp/stock/?code={c}" target="_blank" rel="noopener">{U[c]["name"]}</a></td>'
                  f'<td class="num{" neg" if v <= -50 else ""}" title="{tip}">{"<b>" if v <= -50 else ""}{v:.1f}%{"</b>" if v <= -50 else ""}</td><td class="num" title="{hi:%Y-%m-%d}">{ym(hi)}</td><td class="num" title="{t:%Y-%m-%d}">{ym(t)}</td>'
                  f'<td class="num" title="{rc:%Y-%m-%d}">{ym(rc) if rc is not None else "—"}</td><td class="num">{cur:.0f}%</td><td class="num">{big}</td><td class="num">{tv:,.0f}</td></tr>')
    return ('<table id="sec"><thead><tr><th class="l" style="width:7%">業種</th><th class="l">銘柄</th><th style="width:12%" title="カーソルを当てると年ごとの最大">最大<br>下落率</th><th style="width:10%">高値</th><th style="width:10%">底</th><th style="width:10%" title="元の高値を終値で回復した月">高値<br>回復</th>'
            f'<th style="width:9%" title="{LAST}の終値が直近1年の高値から何%下か">今</th><th style="width:11%" title="{LAST}時点(億円)">時価<br>総額</th><th style="width:9%" title="{LAST}までの20日平均(億円)">売買<br>代金</th></tr></thead><tbody>{h}</tbody></table>')
stock = stock_section() if SM is not None else ""
CSS = open(R/"docs/kensho_ma25cross.html", encoding="utf8").read().split("<style>")[1].split("</style>")[0]
SC = SM is not None
page = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>半値になった株は戻るか</title><style>{CSS}
th.g{{text-align:center;border-left:1px solid var(--line)}} .ctl{{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}} select,button,input{{background:var(--surface-2);color:var(--ink);border:1px solid var(--line);padding:5px 8px;font-size:13px;border-radius:4px}}
#ls,#sec{{table-layout:fixed}} #sec a{{color:inherit}} #ls td,#sec td{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}} #ls a{{color:inherit}} .no{{color:var(--ink-3)}} details{{margin:10px 0}} summary{{cursor:pointer;color:var(--ink-2)}}
@media (max-width:600px){{#ls{{font-size:10.5px}} #sec{{font-size:10px}} #sec th{{font-size:9px}} #sec th,#sec td{{padding:3px 2px}} #sec .num{{letter-spacing:-.04em}} #ls th{{font-size:9px}} #ls th,#ls td{{padding:3px 2px}} #ls th:nth-child(1){{width:52px!important}} #ls th:nth-child(n+3){{width:11.5%!important}} #ls .num{{letter-spacing:-.03em}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-25</div><h1>半値になった株は戻るか</h1>
<p class="sub">終値が過去250営業日の最高終値の<b>半分以下に初めてなった日</b>から、<b>元の高値を終値で回復したか</b>を数えた。</p>
{main}
<details><summary>数え方と注意</summary><ul class="note">
<li>半値の日 2000-12-19〜2026-11-30 の{len(A):,}件・{A.c.nunique():,}銘柄。半年=125、1年=250、2年=500、3年=750、5年=1,250営業日</li>
<li>期間内に終値で一度でも元の高値に届いた割合。期間がまだ終わっていない件は、その期間の計算に入れていない</li>
<li>半値の日の20日平均売買代金1億円以上。同じ銘柄は、元の高値を回復するか250営業日経つまで数えない</li>
<li><b>今も上場している銘柄だけ</b>。倒産などで消えた株が入らないので、実際より良く見えている可能性が高い</li></ul></details>
<details><summary>状況別に見る</summary>{t4}</details>
<h2>商社・海運は半値になったか（2020年以降）</h2>
<p class="sub">50%以上下げたのは<b>海運の3社だけ、時期は2020年3月だけ</b>。商社はなし。12社とも元の高値を回復した。</p>
{sector()}
<p class="note">直近250営業日の最高終値から最も下げたところ（終値・分割調整後・配当は含まない）。下落率にカーソルを当てると年ごとの最大が出る。</p>
<h2>信用の損益と関係があるか</h2>
<p class="sub">仮説：すぐ戻るのは、レバレッジのかかった買いが一気に整理された直後だから。</p>
<div class="key"><ul>{key}</ul></div>
<h3 class="sub">市場全体の信用評価損益率（半値になった週の週末の値）</h3>{t1}
<details><summary>2020年を除くと</summary>{t2}</details>
<h3 class="sub">買い残が4週間で5%以上減った後か</h3>{t3}
<p class="note">同じ週に多くの株がまとめて半値になるため、件数ほど独立した例は多くない。損益率は相場全体の下げとほぼ連動するので、信用の整理が原因とまでは言えない。</p>
<h3 class="sub">銘柄ごとの信用</h3>{stock}
<h2>銘柄一覧（新しい順）</h2>
<div class="ctl"><select id="yr"><option value="">全期間</option></select><select id="st"><option value="">すべて</option><option value="f">高値を回復</option><option value="n">まだ</option></select><input id="q" placeholder="銘柄名・コード" size="12"><span class="note" id="cnt"></span></div>
<table id="ls"><thead><tr><th class="l" style="width:13%">半値の日</th><th class="l">銘柄</th><th title="{LAST}時点(億円)" style="width:11%">時価<br>総額</th><th title="{LAST}までの20日平均(億円)" style="width:9%">売買<br>代金</th><th title="半値の日から、元の高値を回復するまでの営業日数" style="width:11%">高値<br>回復</th><th title="市場全体の信用評価損益率(半値になった週の週末)" style="width:10%">市場<br>信用</th>{'<th title="その銘柄の信用買いの損の大きさ(推計を3等分した大・中・小)。2021年10月以降だけ" style="width:8%">銘柄<br>の損</th>' if SC else ''}</tr></thead><tbody></tbody></table>
<div class="ctl"><button id="more">もっと見る</button></div>
<p class="note">時価総額・売買代金は億円で{LAST}時点（売買代金は20日平均）。高値回復は半値の日からの営業日数、「—」はまだ。一覧だけは{LAST}までの株価を使う。作成 {D.datetime.now():%Y-%m-%d %H:%M}・自動更新なし</p>
</div><script>
const SC={str(SC).lower()};let A=[],F=[],n=50;const $=i=>document.getElementById(i),fm=v=>v==null?'不明':v>=10000?(v/10000).toFixed(1)+'兆':v>=100?Math.round(v).toLocaleString():''+v;
const dd=(v,a)=>v==null?`<span class="no" title="${{a}}営業日たって未達">—</span>`:`${{v.toLocaleString()}}日`,pc=v=>v==null?'<span class="no">—</span>':`<span title="${{v.toFixed(1)}}%">${{Math.round(v)}}%</span>`;
function draw(){{$('ls').tBodies[0].innerHTML=F.slice(0,n).map(r=>`<tr><td class="l num">${{r[0].slice(2)}}</td><td class="l" title="${{r[2]}}（${{r[1]}}）"><a href="https://kabutan.jp/stock/?code=${{r[1]}}" target="_blank" rel="noopener">${{r[2]}}</a></td><td class="num">${{fm(r[3])}}</td><td class="num">${{fm(r[4])}}</td><td class="num">${{dd(r[5],r[6])}}</td><td class="num" title="市場全体の買い残 4週で${{r[8]==null?'不明':r[8]+'%'}}">${{pc(r[7])}}</td>${{SC?`<td class="num" title="この銘柄の買い残 4週で${{r[10]==null?'不明':r[10]+'%'}}">${{r[9]??'<span class="no">—</span>'}}</td>`:''}}</tr>`).join('');$('cnt').textContent=F.length.toLocaleString()+'件';$('more').hidden=n>=F.length}}
function flt(){{const y=$('yr').value,s=$('st').value,q=$('q').value.trim().toUpperCase();F=A.filter(r=>(!y||r[0].startsWith(y))&&(!s||(s=='f')==(r[5]!=null))&&(!q||r[1].includes(q)||r[2].toUpperCase().includes(q)));n=50;draw()}}
fetch('./data_kensho_half/list.json?v={D.datetime.now():%m%d%H%M}').then(r=>r.json()).then(d=>{{A=d;[...new Set(d.map(r=>r[0].slice(0,4)))].forEach(y=>$('yr').add(new Option(y+'年',y)));flt()}});
$('yr').onchange=$('st').onchange=flt;$('q').oninput=flt;$('more').onclick=()=>{{n+=100;draw()}};
</script></body></html>"""
(R/"docs/kensho_half.html").write_text(page, encoding="utf8", newline="\n")
print(len(rows), rows[:3], "cap不明", sum(r[3] is None for r in rows), "tv不明", sum(r[4] is None for r in rows))
print(key)
