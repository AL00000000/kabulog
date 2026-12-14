"""events.json から docs/kensho_stoplow2.html(2連続ストップ安の翌日)を作る。

再現手順: py fetch.py (Yahoo日足を cache/ に取得・約30分) → py analyze.py → py validate.py → py build_page.py
"""
import json, pathlib, re, statistics as S, collections, html
import pandas as pd

HERE = pathlib.Path(__file__).parent
DOCS = HERE.parent / "docs"
ev = [e for e in json.loads((HERE / "events.json").read_text()) if "cc" in e]

names = {}
for p in [HERE.parent / "cache_jpx" / "data_j_latest.xls"]:
    d = pd.read_excel(p, dtype=str)
    names.update(dict(zip(d["コード"], d["銘柄名"])))

css = re.findall(r"<style>.*?</style>", (DOCS / "kensho_fermi_sankasha.html").read_text(encoding="utf-8"), re.S)
css = "\n".join(css[:2])


def st(xs):
    xs = [x for x in xs if x is not None]
    return dict(n=len(xs), med=S.median(xs), mean=S.mean(xs), up=sum(x > 0 for x in xs),
                dn=sum(x < 0 for x in xs))


def pct(x):
    cls = "pos" if x > 0 else "neg" if x < 0 else ""
    return f'<td class="n {cls}">{x:+.2f}%</td>'


def row(label, xs, hl=False):
    s = st(xs)
    return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]:,}</td>{pct(s["med"])}{pct(s["mean"])}'
            f'<td class="n">{s["up"] / s["n"]:.0%}</td></tr>')


HEAD = '<tr><th>対象</th><th>件数</th><th>中央値</th><th>平均値</th><th>翌日上昇の割合</th></tr>'
recent = [e for e in ev if e["d2"] >= "2024"]
cnt = collections.Counter(e["d2"] for e in ev)
big = {d for d, k in cnt.items() if k >= 10}
s_all, s_rec = st([e["cc"] for e in ev]), st([e["cc"] for e in recent])

main_tbl = "".join([
    row("<b>2024年以降</b>", [e["cc"] for e in recent], True),
    row("全期間（2000〜2026年）", [e["cc"] for e in ev]),
    row("全期間・同じ日に10件以上集中した日を除く", [e["cc"] for e in ev if e["d2"] not in big]),
    row("全期間・集中した日だけ（2011-03-15など）", [e["cc"] for e in ev if e["d2"] in big]),
    row("2010年以降", [e["cc"] for e in ev if e["d2"] >= "2010"]),
])
ohlc_tbl = ""
for k, lab in [("cc", "終値（前日比）"), ("oc", "始値"), ("hc", "高値"), ("lc", "安値")]:
    a, r = st([e.get(k) for e in ev]), st([e.get(k) for e in recent])
    ohlc_tbl += f'<tr><td>{lab}</td>{pct(r["med"])}{pct(r["mean"])}{pct(a["med"])}{pct(a["mean"])}</tr>'
year_tbl = ""
for y in sorted({e["d2"][:4] for e in ev}):
    xs = [e["cc"] for e in ev if e["d2"][:4] == y]
    year_tbl += row(y + ("年" if True else ""), xs, y >= "2024")

ev_rows = ""
for e in sorted(recent, key=lambda e: e["d2"], reverse=True):
    nm = html.escape(names.get(e["code"], ""))
    third = "ストップ安" if e.get("s3") else ""
    ev_rows += (f'<tr><td class="l">{e["d2"]}</td><td class="l">{e["code"]}</td><td class="l w">{nm}</td>'
                f'<td class="n">{e["price2"]:,.0f}</td>{pct(e["cc"])}'
                + (pct(e["oc"]) if e.get("oc") is not None else '<td class="n">—</td>')
                + f'<td class="l">{third}</td></tr>')

causes = json.loads((HERE / "causes.json").read_text(encoding="utf-8"))
cg = collections.defaultdict(list)
for o in causes:
    cg[o["cat"]].append(o)
cat_tbl = ""
for cat, os_ in sorted(cg.items(), key=lambda x: -len(x[1])):
    xs = [o["next"] for o in os_ if o["next"] is not None]
    ex = "、".join(dict.fromkeys(o["name"].replace("\u3000", "") for o in os_))
    ex = ex if len(ex) <= 60 else ex[:60] + "…"
    cat_tbl += (f'<tr><td>{cat}</td><td class="n">{len(os_)}</td>{pct(S.median(xs))}{pct(S.mean(xs))}'
                f'<td class="l w">{html.escape(ex)}</td></tr>')
cause_rows = ""
for o in sorted(causes, key=lambda o: o["d1"], reverse=True):
    src = f'<a href="{html.escape(o["url"])}" target="_blank" rel="noopener">{html.escape(o["basis"])}</a>' if o["url"] else html.escape(o["basis"])
    cause_rows += (f'<tr><td class="l">{o["d1"]}</td><td class="l">{o["code"]}</td><td class="l w">{html.escape(o["name"])}</td>'
                   f'<td class="n">{o["run"]}</td><td class="n">{o["r20"]:+.0f}%</td>'
                   + (pct(o["next"]) if o["next"] is not None else '<td class="n">—</td>')
                   + f'<td class="l">{o["cat"]}</td><td class="l w">{html.escape(o["cause"])}</td><td class="l w">{src}</td><td class="l">{o["conf"]}</td></tr>')

import single_sections
sg = single_sections.build(pct)
import double_high_section
dh = double_high_section.build(pct)
import open_extreme_section
ox = open_extreme_section.build(pct)

page = f"""<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2連続ストップ安・ストップ高の翌日</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
{css}
<style>td.pos{{color:var(--pos)}} td.neg{{color:var(--neg)}}</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <div class="eyebrow">仮説検証等 ／ 2026-12-12（2026-12-14 追記）／ 自動更新なし</div>
  <h1>2連続ストップ安・ストップ高の翌日</h1>
  <p class="sub">2営業日続けて引けでストップ安になった銘柄が、その次の営業日にどう動いたか。2000年1月〜2026年11月の{len(ev):,}件を集計しました。値動きは「2日目の終値→翌日の終値」の前日比です。2連続ストップ高の{dh["n"]:,}件は<a href="#high2">08</a>、翌日の始値がその日の高値・安値になりやすいかの検証は<a href="#openext">09</a>にあります。</p>
  <div class="cards">
    <div class="card" style="--c:var(--neg)"><div class="lbl">2024年以降<br>ストップ安翌日の中央値</div><div class="big">{s_rec["med"]:+.2f}%</div><div class="foot">n={s_rec["n"]}</div></div>
    <div class="card" style="--c:var(--neg)"><div class="lbl">2024年以降<br>ストップ安翌日の平均値</div><div class="big">{s_rec["mean"]:+.2f}%</div><div class="foot">上昇 {s_rec["up"]} ／ 下落 {s_rec["dn"]}</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">全期間<br>ストップ安翌日の中央値</div><div class="big">{s_all["med"]:+.2f}%</div><div class="foot">n={s_all["n"]:,}</div></div>
    <div class="card" style="--c:var(--slate)"><div class="lbl">全期間<br>ストップ安翌日の平均値</div><div class="big">{s_all["mean"]:+.2f}%</div><div class="foot">上昇 {s_all["up"]} ／ 下落 {s_all["dn"]}</div></div>
  </div>
</header>

<section>
  <h2><span class="n">00</span>本人の依頼</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-12</p>
  <blockquote class="req">2連続ストップ安になった過去の株を遡れるだけ遡って、その次の日の値動きの中央値と平均値を調べて</blockquote>
  <blockquote class="req">2024年以降に絞るとどうなる？</blockquote>
</section>

<section>
  <h2><span class="n">01</span>結果</h2>
  <p class="lead">翌日は下がるほうが多く、2024年以降はとくに弱い。全期間の数字は、相場全体が崩れた日（2011-03-15の震災で161件、2008年10月、2006年1月のライブドアショック）に件数が集中していて、その翌日の反発に引き上げられています。2024年以降は同じ日に3件以上重なった日がなく、ほぼ個別の悪材料によるストップ安です。</p>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{main_tbl}</tbody></table></div>
  <h3>翌日の始値・高値・安値（2日目の終値と比べて）</h3>
  <div class="scroll"><table><thead><tr><th>翌日の値</th><th>2024年以降 中央値</th><th>2024年以降 平均値</th><th>全期間 中央値</th><th>全期間 平均値</th></tr></thead><tbody>{ohlc_tbl}</tbody></table></div>
  <p class="small">翌日も3日連続でストップ安になったのは全期間で{sum(1 for e in ev if e.get("s3"))}件、2024年以降で{sum(1 for e in recent if e.get("s3"))}件。</p>
  <h3>年別（翌日の終値）</h3>
  <div class="scroll"><table><thead>{HEAD}</thead><tbody>{year_tbl}</tbody></table></div>
</section>

<section>
  <h2><span class="n">02</span>定義と方法</h2>
  <ul>
    <li><strong>ストップ安</strong>：終値が、前日終値を基準値段として東証の制限値幅表から計算したストップ安値段と一致した日。ザラ場でタッチしただけの日は数えない。</li>
    <li><strong>2連続</strong>：その2日目を1件とする。3日以上続いた場合も2日目の1件だけ（その時点では3日目が来るか分からないため）。</li>
    <li><strong>売買不成立の日</strong>：Yahooでは出来高0の横ばいで記録される。次に約定した日の寄り値がストップ安気配の値段以下なら、気配のままストップ安だったとみなし、気配値段を基準値段として続けた。</li>
    <li><strong>データ</strong>：現在上場している3,707銘柄の日足（Yahoo Finance、2000年〜、分割履歴から未調整株価を復元）。Yahooが祝日も出来高0の行で埋めるため、全銘柄の出来高から立会日を決め直した。株探の日足は300営業日しか遡れないので使っていない。</li>
    <li><strong>検証</strong>：株ログの「ストップ高・安」タブが2026-07以降に保存した株探のストップ安一覧と照合し、一致153件・見逃し3件・余分1件。</li>
  </ul>
</section>

<section>
  <h2><span class="n">03</span>注意点</h2>
  <div class="caveats">
    <div class="cv"><h4>上場廃止銘柄が入っていない（生存バイアス）</h4><p>Yahooに残っていないため。2連続ストップ安のあと上場廃止になった銘柄は翌日も悪かったはずなので、実際の中央値・平均値はこのページの数字より悪いと考えるのが自然（推測、規模は測れていない）。</p></div>
    <div class="cv"><h4>2009年以前の値幅表はデータからの復元</h4><p>データ上、値幅表は2010年1月（arrowhead稼働）に今の表へ切り替わっている（例：1,000〜1,500円は旧200円→現300円）。旧表は「終値=安値で大きく下げた日」の下げ幅を価格帯ごとに数えた最頻値から作ったAIの推定で、JPXの旧規則の原文は確認できていない。2000〜2005年は判定精度が落ちている可能性がある。</p></div>
    <div class="cv"><h4>値幅拡大の日</h4><p>連続ストップで売買不成立が続いたあとの値幅拡大（2020-08以降は4倍）は、2日続けて「売買不成立」か「ストップ値段だけで約定」だった場合に考慮している。それ以外の連続では拡大しない前提。</p></div>
  </div>
</section>

<section>
  <h2><span class="n">04</span>2024年以降の全{len(recent)}件</h2>
  <p class="small">銘柄名は2026年9月末のJPX上場銘柄一覧から。株価は2日目の終値（当時の値、分割前の単位）。</p>
  <div class="scroll"><table><thead><tr><th class="l">2日目</th><th class="l">コード</th><th class="l">銘柄名</th><th>2日目終値</th><th>翌日 終値</th><th>翌日 始値</th><th class="l">翌日</th></tr></thead><tbody>{ev_rows}</tbody></table></div>
</section>

<section>
  <h2><span class="n">05</span>直近3年（2023-12-12以降）の{len(causes)}件と、原因になったとみられる出来事</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-12</p>
  <blockquote class="req">ここ3年の2連以上ストップ安のなった銘柄と、その理由になったであろう出来事についてまとめて。</blockquote>
  <p class="lead">一番多いのは<b>材料の悪化ではなく、急騰の反動</b>（{len(cg["急騰の反動"])}件）。直前20営業日で2倍〜十数倍に上がっていた銘柄が、悪材料の見出しもないまま2日続けてストップ安になっている。次が業績の下方修正・赤字見通し（{len(cg["業績悪化"])}件）。</p>
  <div class="scroll"><table><thead><tr><th>原因の分類</th><th>件数</th><th>翌日 中央値</th><th>翌日 平均値</th><th class="l">銘柄</th></tr></thead><tbody>{cat_tbl}</tbody></table></div>
  <p class="small">「翌日」は2日目の終値→翌日の終値。1〜5件の分類は標本が少なく、傾向とは言えない。</p>
  <h3>全件</h3>
  <p class="small">原因は Claude の判定。根拠の欄が「開示」「株探記事」のものは見出し・記事で確認したもの、「推測」は個別の悪材料の見出しが見当たらず、直前の急騰（「直前20日」列）から反動と判断したもの。2025年1月以前の32件は、株探のニュース一覧が遡れないため、別のAIエージェントがウェブ検索で調べた（出典リンク付き）。銘柄名は2026年9月末時点。住石HDは株探では3/8から3日連続だが、Yahooのデータでは3/8を判定できず3/11起点になっている。</p>
  <div class="scroll"><table><thead><tr><th class="l">1日目</th><th class="l">コード</th><th class="l">銘柄名</th><th>連続</th><th>直前20日</th><th>翌日</th><th class="l">分類</th><th class="l">原因とみられる出来事</th><th class="l">根拠</th><th class="l">確度</th></tr></thead><tbody>{cause_rows}</tbody></table></div>
</section>

<section>
  <h2><span class="n">06</span>2連続に限らない「ストップ安になった日」の翌日</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-13</p>
  <blockquote class="req">ストップ安の次の日　だけで絞り直して。<br>また、ストップ高の次の日でも調べて。<br>ストップ高の方はその後2ヶ月、半年、一年も追って</blockquote>
  <p class="lead">前日はストップ安でなく、その日に引けでストップ安（または売買不成立のままストップ安気配）になった「1日目」の{sg["low_n"]:,}件。起点はその日の終値で、翌営業日の終値までの前日比です（翌日もストップ安だった場合を含む）。比較対象は全銘柄・全営業日の同じ日数の騰落率（5日おきに抽出）。</p>
  {sg["low_tbl"]}
  <p class="small">全期間の数字は、2024-08-05（484件）や2011-03-14（284件）のような相場全体の暴落日にまとめて出たストップ安が翌日に反発したぶんを含みます。個別の悪材料によるストップ安に近いのは「20件以上集中した日を除く」の行です。2024年以降の1,349件のうち484件（36%）は2024-08-05の1日です。</p>
</section>

<section>
  <h2><span class="n">07</span>ストップ高になった日の翌日と、2か月・半年・1年後</h2>
  <p class="lead">同じ判定でストップ高の「1日目」{sg["high_n"]:,}件。起点はストップ高の日の終値（買えた場合の値段）で、そこから1・40・120・245営業日後の終値までの騰落率です。<b>翌日は上がりやすいが、2か月後以降は中央値で比較対象を大きく下回る。</b>平均値がプラスなのは、数倍〜数十倍になった一部の銘柄が引き上げているためで、典型的な銘柄の姿は中央値のほうです。</p>
  {sg["high_tbl"]}
  <p class="small">2か月・半年・1年後は、その期間内に上場廃止になった銘柄が入らない（データがない）ので、実際より良く出ています。分割の調整漏れとみられる1日2.5倍超・0.4倍未満の動きを途中に含む区間は除外しました。2026年に近い事象ほど1年後のデータがまだなく、件数が減っています。</p>
  <p class="small">判定の確認：株探のストップ高・安一覧を日々保存した記録（2026年7〜11月）と照合し、ストップ高の1日目は477件中460件一致（見逃し17・余分3）、ストップ安の1日目は136件中132件一致。見逃しには新規上場直後の銘柄（150A・584A・604Aなど）が含まれます。</p>
</section>

<section id="high2">
  <h2><span class="n">08</span>2連続ストップ高の翌日</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-14</p>
  <blockquote class="req">2連ストップ高になった銘柄の翌日の平均値と中央値を出して、それを株ログにも入れて、</blockquote>
  <p class="lead">2営業日続けて引けでストップ高になった{dh["n"]:,}件（{dh["codes"]:,}銘柄、2000年1月〜2026年12月）。翌日の終値は<b>2024年以降で中央値{dh["rec"]["med"]:+.2f}%・平均{dh["rec"]["mean"]:+.2f}%</b>、全期間で中央値{dh["all"]["med"]:+.2f}%・平均{dh["all"]["mean"]:+.2f}%。数え方は2連続ストップ安と同じで、2日目の終値が起点、3日以上続いた場合も2日目の1件だけです。</p>
  {dh["tbl"]}
  <p class="small">上げは寄り付きに集中しています。2024年以降、翌日の始値で買って終値で売った場合は中央値{dh["o2c"]["med"]:+.2f}%・平均{dh["o2c"]["mean"]:+.2f}%です。2日目の終値はストップ高なので、買い注文が残っていて実際には買えないことも多く、「翌日の終値」の数字はそのまま取れる利益ではありません。</p>
  <p class="small">翌日も3日連続でストップ高になった割合は、全期間で{dh["third"]:.0%}、2024年以降で{dh["third_rec"]:.0%}。翌日が売買不成立（買い気配のまま）の{dh["notrade"]}件は、終値の代わりに気配値段で計算し、始値・高値・安値からは外しています。比較対象（全銘柄・全営業日の翌日）は中央値{dh["base"]["med"]:+.2f}%・平均{dh["base"]["mean"]:+.2f}%。</p>
  <p class="small">判定の確認：株探のストップ高一覧を日々保存した記録（2026年7〜12月のうち3営業日続けて記録がある85日）と照合し、86件中82件一致（見逃し4・余分1）。分割の調整漏れとみられる動きを含む12件は除外。上場廃止銘柄は入っていません。</p>
  <h3>年別（翌日の終値）</h3>
  {dh["years"]}
</section>

<section id="openext">
  <h2><span class="n">09</span>翌日の始値は、その日の高値（安値）になりやすいか</h2>
  <p class="small"><span class="badge m">原文ママ</span>2026-12-14</p>
  <blockquote class="req">2連続ストップ高の場合は、その翌日始め値が、その日の最高値になりやすい傾向、逆はその日の始め値が最安値になりやすい傾向っていう風になるんじゃないかっていうのを考えていって、それを仮説検証したい。で、もし、ぴったりそうではないとしても、その時の始め値が高値安値、その日の高値安値とどのくらいずれるかっていうのも中央値平均値を出してほしい。</blockquote>
  <p class="lead">「逆」は2連続ストップ安の翌日のことと解釈しました（AIの解釈）。<b>ストップ高側は弱い傾向だけあり、ストップ安側は近年では成り立ちません。</b>2024年以降、ストップ高の翌日に始値がそのまま高値だったのは{ox["h"]["eq_high"]:.1%}で、始値から高値まで中央値{ox["h"]["up_med"]:+.2f}%の上昇余地がありました。ストップ安の翌日に始値がそのまま安値だったのは{ox["l"]["eq_low"]:.1%}で、始値からさらに中央値{ox["l"]["dn_med"]:+.2f}%下げています。</p>
  <h3>始値が高値・安値と一致した割合</h3>
  {ox["share"]}
  <h3>始値から高値・安値までのずれ</h3>
  {ox["gap"]}
  <p class="small">全期間のストップ安は始値＝安値が{ox["lall"]["eq_low"]:.1%}と高く見えますが、震災やリーマン期のように多くの銘柄が同時にストップ安になった日の翌日の反発が押し上げていて、除くと{ox["lcl"]["eq_low"]:.1%}です。2024年以降のストップ安は{ox["l"]["n"]}件と少なく、割合には数ポイントの誤差があります。</p>
  <p class="small">「同じ値幅の通常の日」は、全銘柄の通常の日（5日おきに抽出）を、その日の値幅（高値÷安値）の分布がそろうように重みづけしたもの。値動きが小さい日ほど始値と高値・安値は一致しやすいため、そろえないと比べられません。1日中同じ値段だった日（2024年以降でストップ高{ox["h"]["flat"]}件・ストップ安{ox["l"]["flat"]}件）は始値が高値でも安値でもあるので除きました。始値・高値・安値は株探の日足と直近18件を照合し、すべて一致。</p>
</section>

<footer>
  集計：Claude（2026-12-12、2026-12-14 追記）。株価：Yahoo Finance 日足。制限値幅：<a href="https://www.jpx.co.jp/equities/trading/domestic/06.html" target="_blank" rel="noopener">JPX 内国株の売買制度</a>。スクリプトとデータはリポジトリの <code>kensho_stoplow2/</code>（再現は fetch.py → analyze.py → validate.py → single_day.py → double_high.py → open_extreme.py → build_page.py）。
</footer>
</div>
</body>
</html>
"""
(DOCS / "kensho_stoplow2.html").write_text(page, encoding="utf-8")
print("wrote", DOCS / "kensho_stoplow2.html", len(page))
