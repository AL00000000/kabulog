# data/result.json から docs/kensho_roundtrip.html を作る
import json, re
from pathlib import Path

HERE = Path(__file__).parent
DOCS = HERE.parent / "docs"
R = json.loads((HERE / "data/result.json").read_text(encoding="utf8"))
css = re.search(r"<style>(.*?)</style>", (DOCS / "kensho_size.html").read_text(encoding="utf8"), re.S).group(1)


def f(v, sign=True, unit="%"):
    if v is None:
        return "—"
    cls = "pos" if v > 0 else "neg" if v < 0 else ""
    s = (f"{v:+.1f}" if sign else f"{v:.1f}") + unit
    return f'<span class="{cls}">{s}</span>'


def ci(t):
    return f'{f(t[0])}<span class="small"> ({t[1]:+.1f}〜{t[2]:+.1f})</span>'


def chart(rows, key, title):
    W, H, L, T = 760, 250, 130, 20
    lo = min(min(r[key][1] for r in rows), -2) - 2
    hi = max(max(r[key][2] for r in rows), 2) + 2
    x = lambda v: L + (v - lo) / (hi - lo) * (W - L - 20)
    rh = (H - T - 30) / len(rows)
    s = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{title}" style="font-family:IBM Plex Mono,monospace;font-size:11px">']
    for t in range(int(lo // 5 * 5), int(hi) + 1, 5):
        if t < lo:
            continue
        s.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{T}" y2="{H-30}" stroke="var(--line{"" if t == 0 else "-soft"})" stroke-width="{1.5 if t == 0 else 1}"/>')
        s.append(f'<text x="{x(t):.1f}" y="{H-14}" text-anchor="middle" fill="var(--ink-3)">{t:+d}</text>')
    for i, r in enumerate(rows):
        y = T + rh * (i + .5)
        m, a, b = r[key]
        c = "var(--neg)" if b < 0 else "var(--slate)"
        s.append(f'<text x="{L-10}" y="{y+4:.1f}" text-anchor="end" fill="var(--ink-2)" style="font-family:Zen Kaku Gothic New,sans-serif;font-size:12px">{r["band"]}</text>')
        s.append(f'<line x1="{x(a):.1f}" x2="{x(b):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="3" stroke-linecap="round" opacity=".45"/>')
        s.append(f'<circle cx="{x(m):.1f}" cy="{y:.1f}" r="5.5" fill="{c}"/>')
        s.append(f'<text x="{x(m):.1f}" y="{y-9:.1f}" text-anchor="middle" fill="var(--ink)">{m:+.1f}</text>')
    s.append("</svg>")
    return "".join(s)


def summary_table(rows):
    h = ['<div class="scroll"><table><thead><tr><th>上昇した日の時価総額</th><th>件数</th><th>3か月後</th><th>6か月後</th><th>1年後</th>'
         '<th>上昇分の維持率(1年後・中央値)</th><th>行ってこい率</th><th>1年後も上昇日以上</th><th>さらに+50%</th><th>対照群 1年(中央値)</th></tr></thead><tbody>']
    for r in rows:
        h.append(f'<tr><td>{r["band"]}</td><td class="n">{r["n"]:,}</td><td class="n">{f(r["r60"])}</td><td class="n">{f(r["r125"])}</td><td class="n">{f(r["r250"])}</td>'
                 f'<td class="n">{r["keep250"]:.2f}</td><td class="n">{r["roundtrip"]:.1f}%</td><td class="n">{r["hold"]:.1f}%</td><td class="n">{r["up50"]:.1f}%</td><td class="n">{f(r["ctl_r250"])}</td></tr>')
    h.append("</tbody></table></div>")
    return "".join(h)


def excess_table():
    h = ['<div class="scroll"><table><thead><tr><th>上昇した日の時価総額</th>']
    ps = list(R["excess"])
    h += [f"<th>{p}<br>3か月 / 1年</th>" for p in ps]
    h.append("</tr></thead><tbody>")
    for i in range(6):
        h.append(f'<tr><td>{R["excess"][ps[0]][i]["band"]}</td>')
        for p in ps:
            r = R["excess"][p][i]
            h.append(f'<td class="n">{f(r["ex60"][0])} / {f(r["ex250"][0])}<br><span class="small">n={r["n"]:,}</span></td>')
        h.append("</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


EV = [x for x in json.loads((HERE / "data/events.json").read_text(encoding="utf8")) if "ex250" in x and x["cap"] > 0]
import math, statistics as st


def _rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
    for k, i in enumerate(o):
        r[i] = k
    return r


def spearman(a, b):
    ra, rb = _rank(a), _rank(b); m = (len(a) - 1) / 2
    return sum((x - m) * (y - m) for x, y in zip(ra, rb)) / math.sqrt(sum((x - m) ** 2 for x in ra) * sum((y - m) ** 2 for y in rb))


CO = {}
for nm, lo, hi in [("全期間", "2001", "2025"), ("2001〜2012", "2001", "2012"), ("2013〜2019", "2013", "2019"), ("2020〜2025", "2020", "2025")]:
    e = [x for x in EV if lo <= x["d"][:4] <= hi]
    c = [math.log(x["cap"]) for x in e]
    CO[nm] = dict(n=len(e), ex60=spearman(c, [x["ex60"] for x in e]), ex250=spearman(c, [x["ex250"] for x in e]),
                  rt=spearman(c, [x["keep250"] <= 0.2 for x in e]))
import random
from collections import defaultdict


def sp_ci(e, key, n=300):
    g = defaultdict(list)
    for x in e:
        g[x["d"][:7]].append(x)
    ms = list(g.values()); rnd = random.Random(1); vals = []
    for _ in range(n):
        smp = [y for m in (rnd.choice(ms) for _ in ms) for y in m]
        vals.append(spearman([math.log(y["cap"]) for y in smp], [y[key] for y in smp]))
    vals.sort()
    return spearman([math.log(y["cap"]) for y in e], [y[key] for y in e]), vals[int(n * .025)], vals[int(n * .975)]


REG = []
for nm, lo, hi in [("2013-01〜2016-12", "2013-01", "2016-12"), ("2017-01〜2019-12", "2017-01", "2019-12"), ("2020-01〜2022-03", "2020-01", "2022-03"),
                   ("2022-04〜2023-03(市場区分再編〜要請前)", "2022-04", "2023-03"), ("2023-04〜2025-11(PBR要請後)", "2023-04", "2025-12")]:
    e = [x for x in EV if lo <= x["d"][:7] <= hi]
    bands = [st.median([x["ex250"] for x in e if a <= x["cap"] < b]) * 100 for a, b in [(0, 300), (300, 3000), (3000, 1e12)]]
    REG.append(dict(p=nm, n=len(e), c60=sp_ci(e, "ex60"), c250=sp_ci(e, "ex250"), b=bands))


def regime_section():
    h = ['<div class="scroll"><table><thead><tr><th>上がった日の時期</th><th>件数</th><th>相関 3か月後</th><th>相関 1年後</th><th>1年後 対照群差<br>300億未満 / 300〜3000億 / 3000億以上</th></tr></thead><tbody>']
    for r in REG:
        h.append(f'<tr><td>{r["p"]}</td><td class="n">{r["n"]:,}</td><td class="n">{r["c60"][0]:+.2f}<span class="small"> ({r["c60"][1]:+.2f}〜{r["c60"][2]:+.2f})</span></td>'
                 f'<td class="n">{r["c250"][0]:+.2f}<span class="small"> ({r["c250"][1]:+.2f}〜{r["c250"][2]:+.2f})</span></td><td class="n">{" / ".join(f(v) for v in r["b"])}</td></tr>')
    h.append("</tbody></table></div>")
    return "".join(h)


EV.sort(key=lambda x: x["cap"])
DE = []
for k in range(10):
    g = EV[k * len(EV) // 10:(k + 1) * len(EV) // 10]
    DE.append(dict(lo=g[0]["cap"], hi=g[-1]["cap"], n=len(g), rt=sum(x["keep250"] <= 0.2 for x in g) / len(g) * 100,
                   up=sum(x["r250"] >= 0.5 for x in g) / len(g) * 100, ex60=st.median(x["ex60"] for x in g) * 100,
                   ex250=st.median(x["ex250"] for x in g) * 100))


def decile_section():
    h = ['<div class="scroll"><table><thead><tr><th>上がった日の時価総額(10分位)</th><th>件数</th><th>3か月後 対照群差</th><th>1年後 対照群差</th><th>行ってこい率</th><th>さらに+50%</th></tr></thead><tbody>']
    for d in DE:
        h.append(f'<tr><td>{d["lo"]:,}〜{d["hi"]:,}億円</td><td class="n">{d["n"]:,}</td><td class="n">{f(d["ex60"])}</td><td class="n">{f(d["ex250"])}</td><td class="n">{d["rt"]:.1f}%</td><td class="n">{d["up"]:.1f}%</td></tr>')
    h.append('</tbody></table></div><div class="scroll"><table><thead><tr><th>時期</th><th>件数</th><th>3か月後 対照群差</th><th>1年後 対照群差</th><th>行ってこい(該当=1)</th></tr></thead><tbody>')
    for k, v in CO.items():
        h.append(f'<tr><td>{k}</td><td class="n">{v["n"]:,}</td><td class="n">{v["ex60"]:+.3f}</td><td class="n">{v["ex250"]:+.3f}</td><td class="n">{v["rt"]:+.3f}</td></tr>')
    h.append("</tbody></table></div>")
    return "".join(h)


HR = json.loads((HERE / "data/holders_result.json").read_text(encoding="utf8"))


def holders_section():
    h = ['<div class="scroll"><table><thead><tr><th>上がった日の時価総額</th><th>件数</th><th>海外比率 上昇前</th><th>海外比率 1年の変化</th><th>対照群の変化</th><th>差(95%区間)</th><th>海外比率が増えた割合<br>上昇株 / 対照群</th><th>信託口 1年の変化<br>上昇株 / 対照群</th></tr></thead><tbody>']
    for r in HR["mean"]:
        h.append(f'<tr><td>{r["band"]}</td><td class="n">{r["n"]:,}</td><td class="n">{r["f0"]:.2f}%</td><td class="n">{f(r["dF"][0], unit="pt")}</td><td class="n">{f(r["ctl_dF"], unit="pt")}</td>'
                 f'<td class="n">{f(r["exF"][0], unit="pt")}<span class="small"> ({r["exF"][1]:+.2f}〜{r["exF"][2]:+.2f})</span></td><td class="n">{r["up"]:.0f}% / {r["ctl_up"]:.0f}%</td><td class="n">{f(r["dT"][0], unit="pt")} / {f(r["ctl_dT"], unit="pt")}</td></tr>')
    h.append('</tbody></table></div><div class="scroll"><table><thead><tr><th>上がった日の時価総額</th><th>件数</th><th>海外比率と1年後成績の順位相関</th><th>海外比率が増えた株 1年後対照群差</th><th>増えなかった株</th></tr></thead><tbody>')
    for r in HR["mech"]:
        h.append(f'<tr><td>{r["band"]}</td><td class="n">{r["n"]:,}</td><td class="n">{r["rho_F"]:+.3f}</td><td class="n">{f(r["ex_up"])} <span class="small">(n={r["n_up"]})</span></td><td class="n">{f(r["ex_dn"])} <span class="small">(n={r["n_dn"]})</span></td></tr>')
    h.append("</tbody></table></div>")
    return "".join(h)


ALL = R["periods"]["全期間"]
EX = R["excess"]["全期間"]
EX2 = R["excess"]["2020〜2025"]
RE = R["reach500"]
html = f"""<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>小型株の上昇は行ってこいになりやすいか</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>{css}
.quote{{border-left:3px solid var(--brass);padding:4px 0 4px 16px;color:var(--ink-2);margin:18px 0}}
.verdict{{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--brass);padding:16px 20px;margin:26px 0;box-shadow:var(--shadow)}}
.verdict ul{{margin:8px 0 0;padding-left:20px}}
</style>
</head>
<body><div class="wrap">
<header class="top">
  <div class="eyebrow">仮説検証 · 2026-11-30</div>
  <h1>時価総額が小さいまま上がった株は、行ってこいになりやすいか</h1>
  <p class="sub">2001〜2025年に「3か月で+50%以上」上がった<b>{sum(r["n"] for r in ALL):,}件</b>を、上がった日の時価総額で6帯に分け、その後1年の値動きを比べた。</p>
</header>

<div class="quote"><b>本人の仮説(要旨・本人の発言を整理したもの):</b> 時価総額500億円未満や300億円未満の株が上がっていっても、機関投資家が買うラインに届かないと、継続的な株価上昇やバリュエーションの維持はあまりなく、結局は行ってこいになりやすい。高値で止まり、そのまま上に抜けていかないのではないか。機関が実際に買っているかどうかは問わない。</div>

<div class="cards">
  <div class="card" style="--c:var(--neg)"><div class="lbl">100億円未満で+50%上昇 → 1年後<br>(同じ年・同じ帯の普通の株との差)</div><div class="big">{EX[0]["ex250"][0]:+.1f}pt</div><div class="foot">95%区間 {EX[0]["ex250"][1]:+.1f}〜{EX[0]["ex250"][2]:+.1f}</div></div>
  <div class="card" style="--c:var(--neg)"><div class="lbl">500〜1000億円で+50%上昇 → 1年後<br>(同上)</div><div class="big">{EX[3]["ex250"][0]:+.1f}pt</div><div class="foot">95%区間 {EX[3]["ex250"][1]:+.1f}〜{EX[3]["ex250"][2]:+.1f}</div></div>
  <div class="card" style="--c:var(--slate)"><div class="lbl">行ってこい率(上昇分の8割以上を1年で失う)<br>3000億円未満の5帯</div><div class="big">{min(r["roundtrip"] for r in ALL[:5]):.0f}〜{max(r["roundtrip"] for r in ALL[:5]):.0f}%</div><div class="foot">3000億円以上は {ALL[5]["roundtrip"]:.0f}%</div></div>
</div>

<div class="verdict"><b>結論: 一部だけ支持。「500億円」という線は見えない。</b>
<ul>
<li><b>+50%上がった株は、規模にかかわらず1年後は普通の株に負ける</b>(全期間で6帯とも対照群を{abs(EX[5]["ex250"][0]):.0f}〜{abs(EX[0]["ex250"][0]):.0f}pt下回る)。「上がった後に伸び悩む」のは小型株に限った性質ではない。</li>
<li><b>6帯の中央値では小さいほど悪く見えるが、500億円に段差はなく、銘柄単位の相関は弱い。</b>1年後の対照群差は100億未満 {EX[0]["ex250"][0]:+.1f} → 100〜300億 {EX[1]["ex250"][0]:+.1f} → 300〜500億 {EX[2]["ex250"][0]:+.1f} → 500〜1000億 {EX[3]["ex250"][0]:+.1f} → 1000〜3000億 {EX[4]["ex250"][0]:+.1f} → 3000億以上 {EX[5]["ex250"][0]:+.1f}pt。ただし10分位に細かく分けると順に並ばず、時価総額との順位相関は1年後で{CO["全期間"]["ex250"]:+.2f}(ほぼゼロ)。3か月後でも{CO["全期間"]["ex60"]:+.2f}にとどまる(§03)。</li>
<li><b>規模による差が出るのは、上がってから最初の3か月。</b>3か月後の対照群差は100億未満 {EX[0]["ex60"][0]:+.1f}pt、500〜1000億 {EX[3]["ex60"][0]:+.1f}pt、3000億以上 {EX[5]["ex60"][0]:+.1f}pt で、区間もほぼ重ならない。小型株ほど早く崩れる。</li>
<li><b>行ってこい(上昇分の8割以上を失う)の頻度は規模とほぼ無関係。</b>どの帯でも2割強で、最も小さい10%(27億円以下)はむしろ{DE[0]["rt"]:.0f}%と少ない。小型株は「さらに+50%」も多く、悪いのは中央値で、振れ幅が大きいと見るほうが実態に近い。中央値で見ると、1年後も上昇分の8割以上は残っている。</li>
<li><b>時期で結果が変わる。</b>2020〜2025年は300億円未満がはっきり悪く(1年後 {EX2[0]["ex250"][0]:+.1f}・{EX2[1]["ex250"][0]:+.1f}pt)、3000億円以上だけ対照群並み({EX2[5]["ex250"][0]:+.1f}pt)。2001〜2012年は帯による差がない。</li>
</ul></div>

<section>
<h2><span class="n">01</span>同じ年・同じ帯の普通の株との差</h2>
<p class="lead">+50%上がった株のその後の騰落率から、同じ年・同じ時価総額帯の全銘柄(上がっていない株も含む)の1年騰落率の中央値を引いた。点が中央値、線が95%区間。同じ月に起きた上昇はまとめて再抽出した(相場全体の動きで一緒に上下するため)。</p>
<h3>全期間(2001〜2025)・1年後</h3>
<figure>{chart(EX, "ex250", "1年後の対照群差")}<figcaption>単位はポイント。全帯が0より左 = 上がった株は普通の株より1年で悪い。</figcaption></figure>
<h3>全期間・3か月後</h3>
<figure>{chart(EX, "ex60", "3か月後の対照群差")}<figcaption>3か月後は帯の順にきれいに並ぶ。対照群は1年騰落率の中央値×60/250で3か月分に換算した。</figcaption></figure>
<h3>2020〜2025年・1年後</h3>
<figure>{chart(EX2, "ex250", "2020〜2025 1年後の対照群差")}<figcaption>直近は300億円付近より下が悪く、3000億円以上だけ対照群並み。</figcaption></figure>
<h3>時期別</h3>
{excess_table()}
</section>

<section>
<h2><span class="n">02</span>上がった日から買った場合の騰落率(全期間)</h2>
<p class="lead">対照群を引かない生の数字。騰落率はすべて中央値で、上がった日(60営業日前比で初めて+50%を超えた日)の終値から測った。</p>
{summary_table(ALL)}
<p class="small">上昇分の維持率 = (その後の終値 − 上昇前の終値) ÷ (上がった日の終値 − 上昇前の終値)。1なら上昇分をそのまま維持、0なら上昇前の水準に戻った状態。行ってこい率は維持率0.2以下(上昇分の8割以上を失った)の割合。</p>
<h3>上昇幅別</h3>
<p>判定は+50%を初めて超えた日に行うので、ほとんどが+50〜60%で引っかかる。それより前に+100%以上まで一気に上がった件数は少ない(帯ごとに9〜117件)。</p>
{summary_table(R["by_rise"]["+100%以上"])}
<p class="small">+100%以上の行は件数が少なく、帯の間の差は誤差の範囲。どの帯も1年後は大きく下げている。</p>
</section>

<section>
<h2><span class="n">03</span>細かく分けると: 相関はあるが弱い</h2>
<p class="lead">6帯をやめ、件数が同じになるよう10分位に分けた。下の表は、時価総額(対数)とその後の成績の順位相関(スピアマン)。正の値 = 大きい株ほど成績が良い/行ってこいが多い。</p>
{decile_section()}
<p><b>読み方:</b> 3か月後は小さいほど悪いという並びがおおむね見える(相関+0.09前後)。1年後は全期間で相関ほぼゼロで、10分位の並びもでこぼこ(最小の10%より30〜100億円台のほうが悪い)。行ってこい率は規模でほとんど変わらず、2001〜2012年はむしろ大きいほど多い。小型ほど「さらに+50%」の割合も高く、<b>小型株は上がった後の結果のばらつきが大きく、中央値が少し低い</b>、というのが正確なところ。相関0.1は、時価総額だけでは個別の結果をほとんど予想できない強さ。</p>
</section>

<section>
<h2><span class="n">04</span>東証のPBR要請(2023年3月)の前後</h2>
<p class="lead">本人の追加の問い(要旨): 最近だけ規模の差が出るなら、東証のPBR改革で海外のお金が入りやすくなったという解釈も支持できるか。東証の「資本コストや株価を意識した経営」の要請は2023年3月31日(2022年4月は市場区分の再編)。この前後で、時価総額(対数)との順位相関を比べた。括弧は月単位クラスタ・ブートストラップの95%区間。</p>
{regime_section()}
<p><b>読み方:</b> 1年後の相関がはっきり0を上回るのは2023年4月以降だけ(それ以前は区間が0をまたぐ)。300億円未満は以前から悪いが、要請後は3000億円以上が対照群を上回り、差が開いた。<b>時期は一致する。ただし「海外のお金が原因」はこのデータでは判定できない。</b>同じ時期に、円安、金利上昇、AI・半導体の大型株相場、新NISA(2024年)、TOPIX見直しの公表が重なっている。外国人がプライムを買い越していた事実(株ログ「PBR要請とグロース株」)とは矛盾しないが、銘柄別に海外の保有がどう変わったかは測っていない。対照群差は同じ規模帯の普通の株を引いているので、「大型株全体が強かった」ことだけでは説明できず、<b>大型株は上がった後も買いが続き、小型株は続かなかった</b>という差を測っている。上昇後の期間は約2.7年で、相場局面1回分しかない。</p>
</section>

<section>
<h2><span class="n">05</span>上がった株に海外のお金は入ったか(大株主で確認)</h2>
<p class="lead">§04の解釈を直接確かめた。株探の大株主ページ(上位10名・2024年3月〜2026年9月の半年ごと6時点)を全3,754銘柄ぶん取り、海外の名義(ステート・ストリート、JPモルガン、BNYメロン、HSBC、ノルウェー政府、ケイマン籍ファンドなど)の持株比率を合計して「海外比率」とした。2024年4月〜2025年9月に+50%上がった{HR["n"]:,}件について、上がる直前の基準日から12か月後の基準日までの変化を、同じ基準日・同じ規模帯の全銘柄(対照群)と比べた。区間は月単位のクラスタ・ブートストラップ。</p>
{holders_section()}
<p><b>読み方:</b></p>
<ul>
<li><b>大型株ほど海外比率が増えている。ただしこれは上がった株に限らない。</b>対照群(普通の株)の1年の変化も、300億未満 {HR["mean"][0]["ctl_dF"]:+.2f}pt、300〜3000億 {HR["mean"][1]["ctl_dF"]:+.2f}pt、3000億以上 {HR["mean"][2]["ctl_dF"]:+.2f}pt と大型ほど大きい。2024〜2026年に海外のお金が大型株に入っていたことは、上位10名の範囲で確認できる。</li>
<li><b>上がった株は対照群より少し多く増えたが、区間はどの帯も0をまたぐ。</b>「上がった大型株にだけ海外が入った」とまでは言えない。</li>
<li><b>海外が入った株が上がった後も強かったか</b>は、3000億円以上でだけ「増えた株 {HR["mech"][2]["ex_up"]:+.1f}% 対 増えなかった株 {HR["mech"][2]["ex_dn"]:+.1f}%」と差が出たが、71件しかなく、順位相関はほぼ0({HR["mech"][2]["rho_F"]:+.3f})。仕組みとしては確認できない。</li>
</ul>
<p><b>限界:</b> 上位10名しか見えない。小型株は創業家や取引先で上位10名が埋まり、海外の保有がほとんど見えない(上がる前の海外比率の平均は300億未満で{HR["mean"][0]["f0"]:.2f}%)。小型株に海外が入らなかったのか、入っても見えないのかは区別できない。持株比率なので株価の上昇では変わらないが、海外が買ったのが上昇の原因か結果かも区別できない。データは2024年3月からで、PBR要請(2023年3月)の前と比べることもできない。正確に測るなら、有価証券報告書の「所有者別状況」(外国法人等の比率、全株主ベース)をEDINETから取る必要があり、それにはEDINET APIのキー(無料の利用登録)が要る。</p>
</section>

<section>
<h2><span class="n">06</span>「500億円に届かなかった株」で比べてはいけない理由</h2>
<p>仮説をそのまま「上がったが結局500億円に届かなかった株は行ってこいになったか」と集計すると、ほぼ必ず「はい」になる。届かなかったこと自体が「その後あまり上がらなかった」ことを意味するからで、検証にならない。</p>
<p>実際、500億円未満で+50%上がった{RE["n"]:,}件のうち、1年以内に500億円に届いたのは{RE["reached"]:,}件。1年後の騰落率の中央値は、届いた株が{f(RE["r250_reached"])}、届かなかった株が{f(RE["r250_not"])}で、大きな差がつく。ただしこれは結果で分けただけの数字。</p>
<p>そこで本ページは、<b>上がったその日の時価総額</b>で帯を分けた。その日に分かる情報だけで分けているので、「この規模の株が上がったのを見て買ったらどうなったか」の答えになっている。</p>
</section>

<section>
<h2><span class="n">07</span>方法と限界</h2>
<ul>
<li><b>対象:</b> 現在上場している内国株 {R["n_stocks"]:,}銘柄の2000年以降の日足(Yahoo、配当なし)。</li>
<li><b>上昇の定義:</b> 終値が60営業日前の終値から+50%以上になった最初の日。同じ銘柄は、その後250営業日は数えない(1回の上昇を何度も数えないため)。最後の判定日は{R["last_event"]}(1年後まで測れる日)。</li>
<li><b>時価総額:</b> その日の終値 × その時点の発行済株式数。株式数は多くが2023年3月期末からしか取れず、それより前は取れる最古の値で代用した。<b>2022年以前の時価総額は概算</b>で、その後に増資した会社は過大になる。</li>
<li><b>上場廃止した銘柄は入っていない(生存者バイアス)。</b>上がった後に崩れて上場廃止した小型株が抜けているので、小型株の悪さは<b>実際より軽く出ている可能性</b>がある。逆に、上がった後にTOBで高く買われて消えた株も抜けている。</li>
<li><b>バリュエーション(PER・PBR)は測っていない。</b>過去の利益データが無いため、株価(=時価総額)の維持だけを見た。業績が伸びて株価が維持された場合と、期待だけで維持された場合は区別できない。</li>
<li><b>機関投資家の売買は測っていない</b>(本人の指示どおり、規模と値動きの関係だけを見た)。</li>
<li>「機関が買うライン」の位置は時代によって動きうるが、帯の境界は名目の金額で固定した。</li>
</ul>
<p class="small">2026-11-30時点の固定レポートで、自動更新はしません。スクリプトとデータは kabutan-ranking/kensho_roundtrip/ にあります(analyze.py → build_page.py)。日足と株式数は kensho_yearly/data を流用。</p>
</section>
</div></body></html>
"""
(DOCS / "kensho_roundtrip.html").write_text(html, encoding="utf8")
print("ok", len(html))
