"""data/results.json から docs/kensho_fomc.html を作る。"""
import json
from pathlib import Path

BASE = Path(__file__).parent
DOCS = BASE.parent / "docs"
R = json.loads((BASE / "data" / "results.json").read_text(encoding="utf-8"))
CSS = (BASE / "style.css").read_text(encoding="utf-8")

REQUEST = ("FOMC 直前の株価の動きについて調べたい。まず前提として FOMC の前には市場の何%を利上げするか利上げしないかみたいな予想が出ていて、"
           "それらと直前の動きの相関みたいなことを調べたい。例えば、その前にもう一つ前提として、予想外の利下げがあったら株価は上がり、"
           "予想外の利上げがあったら株価は下がると前提とする。で、利上げ確率が高いと市場に評価されていたのに、据え置きだったというのは"
           "実質的に利下げ方向に動いたという解釈をしてほしい。そういう状況の中で、直前の、例えば、利上げ確率が 94% だった時の直前の、"
           "94% だった時の、直前数日のヘッジとかによる株価の動きとかを、ヘッジが実際の使用因かはどうでもいいので、統計を取って、"
           "どういう動きをしやすいかみたいな結論を出してほしい。")


def f(v, sign=True, unit="%", d=2):
    if v is None:
        return "-"
    s = f"{v:+.{d}f}" if sign else f"{v:.{d}f}"
    return s + unit


def cls(v):
    return "pos" if v > 0 else "neg" if v < 0 else ""


def cell(v, **k):
    return f'<td class="n {cls(v) if v is not None else ""}">{f(v, **k)}</td>'


def pct(v):
    return f'<td class="n">{v:.0f}%</td>'


def stat_row(label, s, hl=False):
    if not s.get("n"):
        return f'<tr><td>{label}</td><td class="n">0</td>' + '<td class="n">-</td>' * 6 + "</tr>"
    g = lambda k, q: s[k][q] if k in s else None
    nk = g("nk_pre5", "mean")
    return (f'<tr{" class=hl" if hl else ""}><td>{label}</td><td class="n">{s["n"]}</td>'
            + cell(g("pre5", "mean")) + pct(g("pre5", "up")) + cell(g("pre1", "mean"))
            + cell(g("day", "mean")) + pct(g("day", "up")) + cell(nk) + "</tr>")


STAT_HEAD = ("<tr><th>区分</th><th>回数</th><th>直前5日 平均</th><th>直前5日 上昇割合</th><th>前日 平均</th>"
             "<th>発表日 平均</th><th>発表日 上昇割合</th><th>日経 直前5日 平均</th></tr>")


def table(head, body):
    return f'<div class="scroll"><table><thead>{head}</thead><tbody>{body}</tbody></table></div>'


b = R["baseline"]
calib_rows = "".join(
    f'<tr{" class=hl" if c["lo"] >= 0.9 else ""}><td>{c["lo"]:.0%}〜{c["hi"]:.0%}</td><td class="n">{c["n"]}</td>'
    f'<td class="n">{c["hit"]}</td><td class="n">{c["hit"] / c["n"] * 100:.1f}%</td><td class="n">{c["avgp"]:.1f}%</td></tr>'
    for c in R["calib"])
prem_rows = "".join(
    f'<tr><td>{g["label"]}</td><td class="n">{g["n"]}</td>{cell(g["mean"])}{pct(g["up"])}</tr>' for g in R["premise"]["groups"])
hike_rows = "".join(stat_row(f'利上げ確率 {x["lo"]:.0%}〜{x["hi"]:.0%}', x, x["lo"] >= 0.8) for x in R["hike_bins"])
cut_rows = "".join(stat_row(f'利下げ確率 {x["lo"]:.0%}〜{x["hi"]:.0%}', x, x["lo"] >= 0.8) for x in R["cut_bins"])
surp_rows = "".join(stat_row(x["label"], x) for x in R["by_surprise"])
era_rows = "".join(stat_row(x["label"], x) for x in R["eras"])
h80_rows = "".join(
    f'<tr><td class="num">{e["d"]}</td><td class="n">{e["p"]:.0%}</td><td class="n">{e["a"]:+.0f}bp</td>'
    + cell(e["pre5"]) + cell(e["day"]) + cell(e["post"]) + "</tr>" for e in R["hike80"])
miss_items = "".join(
    f'<li><strong>{e["d"]}</strong>: 事前は {e["lo"]:+.0f}bp と {e["hi"]:+.0f}bp のうち高い方が {e["p"]:.0%}'
    f'（本命 {e["cert"]:.0%}）→ 実際は {e["a"]:+.0f}bp。直前5日 {f(e["pre5"])}・発表日 {f(e["day"])}</li>' for e in R["misses80"])
ag_items = "".join(
    f'<li><strong>{e["d"]}</strong>: 利上げ確率 {e["p"]:.0%} → 据え置き。直前5日 {f(e["pre5"])}・前日 {f(e["pre1"])}・発表日 {f(e["day"])}</li>'
    for e in R["against"])
t = R["top"]
h = R["hike80_test"]

html = f"""<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FOMC直前の株価と事前確率</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
{CSS}</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div class="eyebrow">仮説検証 · FOMC · {R["range"][0][:4]}–{R["range"][1][:4]}</div>
  <h1>FOMC直前の株価は、事前の利上げ確率で動きが変わるか</h1>
  <p class="sub">定例FOMC <span class="num">{R["n"]}</span>回（{R["range"][0]}〜{R["range"][1]}）で、発表直前に金利先物が織り込んでいた利上げ・利下げ確率と、
  S&amp;P500・日経平均の直前5日／前日／発表日の動きを比べた。2026-12-02掲載、自動更新なし。</p>
</header>

<div class="cards">
  <div class="card" style="--c:var(--teal)"><div class="lbl">直前に本命が90%以上だった会合で、その通りに決まった割合</div>
    <div class="big">{t["hit"] / t["n"] * 100:.1f}%</div><div class="foot">{t["hit"]} / {t["n"]}回</div></div>
  <div class="card" style="--c:var(--brass)"><div class="lbl">「利上げ確率50%以上なのに据え置き」の回数</div>
    <div class="big">{len(R["against"])}回</div><div class="foot">{R["n"]}回中</div></div>
  <div class="card" style="--c:var(--neg)"><div class="lbl">利上げ確率80%以上の会合で、発表日にS&amp;Pが上がった割合</div>
    <div class="big">{h["up"] / h["n"] * 100:.0f}%</div><div class="foot">{h["up"]} / {h["n"]}回（平常時 {b["day_up"]:.0f}%）</div></div>
  <div class="card" style="--c:var(--slate)"><div class="lbl">直前5日の騰落と、結果の予想外の幅との相関</div>
    <div class="big">{R["corr_pre5_surprise"]:+.2f}</div><div class="foot">直前の動きは結果を先取りしていない</div></div>
</div>

<div class="verdict">
  <strong>結論</strong>
  <ul>
    <li><span class="badge m">実測</span><strong>「利上げ94%なのに据え置き」の型は統計にならない。</strong>直前に本命が90%以上なら{t["n"]}回中{t["hit"]}回がその通りで、外れは1994年12月の1回だけ。</li>
    <li><span class="badge m">実測</span><strong>直前5日には決まった型がない。</strong>利上げ確率80%以上の{h["n"]}回でも直前5日は {f(min(e["pre5"] for e in R["hike80"]), d=1)}〜{f(max(e["pre5"] for e in R["hike80"]), d=1)} にばらける。</li>
    <li><span class="badge m">実測</span><strong>予想通りの利上げでも発表日は下がりやすい。</strong>利上げ確率80%以上の{h["n"]}回で発表日に上がったのは{h["up"]}回（平常時の上昇割合 {b["day_up"]:.0f}% なら偶然でこうなる確率 約{h["p_value"] * 100:.0f}%）。</li>
    <li><span class="badge m">実測</span><strong>利下げがほぼ確実な会合は、直前5日が上がりやすい</strong>（利下げ確率90%以上の{R["cut_bins"][-1]["n"]}回すべて上昇）。回数は少ない。</li>
    <li><span class="badge i">推論</span>切り口を多く試したうえでの数字なので、発表日の偏りもたまたまの可能性は残る。事前確率は発表10分前の値で、数日前の確率で同じ表を作ると的中率は下がるはず（未測定）。</li>
  </ul>
</div>

<section>
  <div class="eyebrow">依頼</div>
  <h2>本人の依頼（原文ママ）</h2>
  <p class="quote">{REQUEST}</p>
</section>

<section>
  <div class="eyebrow">方法</div>
  <h2>事前確率の作り方とデータ</h2>
  <div class="steps">
    <div class="step"><h4>予想外の幅（実測データ）</h4>
      <p>サンフランシスコ連銀の <a href="https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/" target="_blank" rel="noopener">USMPD</a> の <span class="kv">MP1</span>。声明発表の前10分〜後20分のフェデラルファンド金利先物の変化から計算した「政策金利の予想外の変更幅」。臨時会合は事前に織り込まれないので除外。</p></div>
    <div class="step"><h4>実際の変更幅</h4>
      <p>FRBの <a href="https://www.federalreserve.gov/monetarypolicy/openmarket.htm" target="_blank" rel="noopener">政策金利変更の履歴</a>。上限・下限のある期間は上限の動き。実施日は会合の翌日のことがあるので会合日から3日以内を対応させた。</p></div>
    <div class="step"><h4>事前の確率</h4>
      <p>実際の変更幅 − 予想外の幅 ＝ 発表直前の予想変更幅。これを25bp刻みで挟む2つの結果の確率に直した（例: 予想 +23.5bp →「据え置きか +25bp か」で +25bp が94%）。CME FedWatch と同じ金利先物を元にした考え方。</p>
      <p>据え置き濃厚の会合も「据え置きか利上げか」「据え置きか利下げか」のどちらかの二択に入る。</p></div>
    <div class="step"><h4>株価</h4>
      <p>Yahoo の S&amp;P500・日経平均の日足終値。<b>直前5日</b>＝会合6営業日前の終値→前日終値、<b>前日</b>＝前々日→前日、<b>発表日</b>＝前日→発表日の終値（米国の発表は引け前）。日経は発表時刻に市場が閉まっているので、発表日の終値までの5営業日を直前とした。</p>
      <p>平常時の基準（1994年以降の全営業日）: 5営業日 平均 {f(b["pre5_mean"])}（上昇 {b["pre5_up"]:.0f}%）、1日 平均 {f(b["day_mean"], d=3)}（上昇 {b["day_up"]:.0f}%）。</p></div>
  </div>
</section>

<section>
  <div class="eyebrow">前提の確認</div>
  <h2>予想外の利下げで上がり、予想外の利上げで下がるか</h2>
  <p>発表をはさむ30分間のS&amp;P500（USMPDの値）。予想外の幅との相関は <span class="num">{R["premise"]["corr"]:+.2f}</span>（n={R["premise"]["n"]}）。前提は成り立つ。</p>
  {table("<tr><th>結果</th><th>回数</th><th>30分の平均騰落</th><th>上昇割合</th></tr>", prem_rows)}
</section>

<section>
  <div class="eyebrow">的中率</div>
  <h2>直前の確率は、どのくらいその通りになったか</h2>
  <p>「本命」＝市場が一番ありそうと見た結果。確率の数字より実際の的中率の方が高めで、FRBが市場を驚かせないよう事前に地ならしをするためとよく言われる<span class="badge i" style="margin-left:6px">推論</span>。</p>
  {table("<tr><th>本命の確率</th><th>回数</th><th>その通り</th><th>的中率</th><th>帯の平均確率</th></tr>", calib_rows)}
  <h3>80%以上で外れた会合</h3>
  <ul>{miss_items}</ul>
  <h3>「利上げ確率50%以上なのに据え置き」（依頼の想定に当たる会合）</h3>
  <ul>{ag_items}</ul>
  <p class="small">逆の「利下げ確率50%以上なのに据え置き」は0回。</p>
</section>

<section>
  <div class="eyebrow">本題</div>
  <h2>事前確率別の、直前と発表日の動き</h2>
  <h3>据え置きか利上げかの二択だった会合（{R["n_hike_binary"]}回）</h3>
  {table(STAT_HEAD, hike_rows)}
  <h3>据え置きか利下げかの二択だった会合（{R["n_cut_binary"]}回）</h3>
  {table(STAT_HEAD, cut_rows)}
  <p class="small">50bp・75bp幅の利上げ・利下げが争点だった会合（2022年の大幅利上げなど）は、この2つの二択に入らないので表に含まない。全{R["n"]}回の平均は次のとおり。</p>
  {table(STAT_HEAD, stat_row("全会合", R["all"]))}
  <h3>利上げ確率80%以上の各回</h3>
  {table("<tr><th>会合</th><th>利上げ確率</th><th>実際</th><th>直前5日</th><th>発表日</th><th>翌日</th></tr>", h80_rows)}
</section>

<section>
  <div class="eyebrow">先取り</div>
  <h2>直前の動きは結果を先取りしていたか</h2>
  <p>直前5日の騰落と予想外の幅の相関 <span class="num">{R["corr_pre5_surprise"]:+.2f}</span>、直前5日と発表日の騰落の相関 <span class="num">{R["corr_pre5_day"]:+.2f}</span>。どちらもほぼゼロ。</p>
  {table(STAT_HEAD, surp_rows)}
  <h3>年代別</h3>
  {table(STAT_HEAD, era_rows)}
  <p>2016年以降は直前5日が上がりやすく（上昇割合 {R["eras"][2]["pre5"]["up"]:.0f}%）、発表日は伸びない。学術研究では「FOMC発表前の24時間に株が上がる」現象が知られている（Lucca &amp; Moench, 2015）<span class="badge i" style="margin-left:6px">文献・今回は検証していない</span>。</p>
</section>

<section>
  <div class="eyebrow">注意</div>
  <h2>この検証の限界</h2>
  <div class="caveats">
    <div class="cv"><h4>確率は発表10分前の値</h4><p>FedWatchの過去の日次確率は無料で手に入らないため、発表直前の先物から逆算した。数日前に94%だったが直前に動いた、という会合はこの表では直前の値で分類される。</p></div>
    <div class="cv"><h4>確率は25bp刻みの二択に直した近似</h4><p>FedWatchのように複数の幅に確率を割り振ってはいない。予想が+23.5bpなら「0bpか+25bpか」の二択とみなしている。</p></div>
    <div class="cv"><h4>回数が少ない区分がある</h4><p>利上げ確率80%以上は{h["n"]}回、利下げ確率90%以上は{R["cut_bins"][-1]["n"]}回。切り口を多く試しているので、偏りの一部は偶然の可能性がある。</p></div>
    <div class="cv"><h4>2026年のデータ</h4><p>USMPDの最終更新は2026-10-30。株価はYahooの終値。</p></div>
  </div>
</section>

<footer>
  データ: Federal Reserve Bank of San Francisco, U.S. Monetary Policy Event-Study Database（Acosta, Ajello, Bauer, Loria, Miranda-Agrippino, 2025）／ Board of Governors of the Federal Reserve System, Open Market Operations ／ Yahoo Finance（S&amp;P500・日経平均）。<br>
  集計スクリプト: kabutan-ranking/kensho_fomc（fetch_data.py → analyze.py → build_page.py）。投資判断の根拠にしないこと。
</footer>
</div>
</body>
</html>
"""
(DOCS / "kensho_fomc.html").write_text(html, encoding="utf-8")
print("wrote", DOCS / "kensho_fomc.html", len(html))
