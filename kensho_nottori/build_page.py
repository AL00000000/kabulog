"""results.json から docs/kensho_nottori.html を作る。使い方: python kensho_nottori/build_page.py
results.json は fetch.py（Yahoo日足）→ screen.py（条件で抽出）→ disc.py（株探の開示一覧）→ final.py（開示の日を除外）で作った結果をまとめたもの。"""
import collections, html, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
CSS = open(os.path.join(ROOT, "kensho_ipo3m", "style.css"), encoding="utf-8").read()
NAMES = json.load(open(os.path.join(ROOT, "short_names.json"), encoding="utf-8"))
EV = D["events"]
KEPT = [e for e in EV if e["kept"]]
MONTHS = [f"{y}-{m:02d}" for y in (2025, 2026) for m in range(1, 13)]
kc = collections.Counter(e["date"][:7] for e in KEPT)
ac = collections.Counter(e["date"][:7] for e in EV)
base = sorted(kc[m] for m in MONTHS)[len(MONTHS) // 2 - 1: len(MONTHS) // 2 + 1]
median = sum(base) / 2


def name(e):
    return html.escape(NAMES.get(e["code"], e["name"] or ""))


# ---- 月別の棒グラフ（開示なし＝濃い色、開示ありで除いた分＝薄い色を上に積む）
W, H, L, T, B = 760, 300, 46, 20, 50
pw = (W - L - 10) / len(MONTHS)
top = 180
y = lambda v: T + (H - T - B) * (1 - v / top)
g = []
for v in range(0, top + 1, 30):
    g.append(f'<line x1="{L}" x2="{W-6}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--line)" stroke-width="0.7"/>'
             f'<text x="{L-6}" y="{y(v)+4:.1f}" text-anchor="end" font-size="11" fill="var(--ink-3)" font-family="IBM Plex Mono,monospace">{v}</text>')
g.append(f'<line x1="{L}" x2="{W-6}" y1="{y(median):.1f}" y2="{y(median):.1f}" stroke="var(--teal)" stroke-width="1.2" stroke-dasharray="4 3"/>'
         '')
for i, m in enumerate(MONTHS):
    x = L + i * pw + pw * 0.16
    w = pw * 0.68
    k, a = kc[m], ac[m]
    tip = f"{m}：{k}件（開示ありで除いた{a-k}件）"
    g.append(f'<g><title>{tip}</title>'
             f'<rect x="{x:.1f}" y="{y(a):.1f}" width="{w:.1f}" height="{y(k)-y(a):.1f}" fill="var(--ink-3)" opacity=".35"/>'
             f'<rect x="{x:.1f}" y="{y(k):.1f}" width="{w:.1f}" height="{y(0)-y(k):.1f}" fill="{"var(--neg)" if k >= 2 * median + 20 else "var(--brass)"}"/></g>')
    g.append(f'<text x="{x+w/2:.1f}" y="{y(a)-4:.1f}" text-anchor="middle" font-size="10.5" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{k}</text>')
    mm = int(m[5:])
    g.append(f'<text x="{x+w/2:.1f}" y="{H-B+15}" text-anchor="middle" font-size="10.5" fill="var(--ink-2)">{mm}</text>')
    if mm == 1:
        g.append(f'<text x="{x:.1f}" y="{H-B+32}" font-size="11.5" fill="var(--ink)" font-weight="700">{m[:4]}年</text>')
# 9423 の印
i = MONTHS.index("2026-11")
xm = L + i * pw + pw / 2
g.append(f'<text x="{xm:.1f}" y="{y(kc["2026-11"]+ (ac["2026-11"]-kc["2026-11"]))-18:.1f}" text-anchor="middle" font-size="10.5" fill="var(--slate)">9423 ▼</text>')
svg = f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="月別の件数">{"".join(g)}</svg>'

# ---- 月別の表
mrows = "".join(
    f'<tr class="{"hl" if kc[m] >= 2 * median + 20 else ""}"><td>{m[:4]}年{int(m[5:])}月{"（22日まで）" if m == "2026-12" else ""}</td>'
    f'<td class="n">{kc[m]}</td><td class="n">{len({e["code"] for e in KEPT if e["date"][:7] == m})}</td>'
    f'<td class="n small">{ac[m]-kc[m]}</td><td class="n small">{ac[m]}</td></tr>'
    for m in MONTHS)

# ---- 2025年3〜5月の日別
dc = collections.Counter(e["date"] for e in KEPT if "2025-03" <= e["date"][:7] <= "2025-05")
peak = sorted(dc.items(), key=lambda x: -x[1])[:10]
prow = "".join(f'<tr><td>{d}</td><td class="n">{n}</td></tr>' for d, n in sorted(peak))

# ---- 全件の一覧（月ごとにたたむ）
def evrow(e):
    hp = (e["h"] / e["pc"] - 1) * 100
    cp = (e["c"] / e["pc"] - 1) * 100
    return (f'<tr class="{"hl" if e["code"] == "9423" else ""}"><td>{e["date"]}　<b>{name(e)}</b> <span class="small">{e["code"]}</span></td>'
            f'<td class="n">{e["pc"]:,.0f}</td><td class="n">{e["h"]:,.0f}<span class="meta pos">{hp:+.1f}%</span></td>'
            f'<td class="n">{e["c"]:,.0f}<span class="meta {"neg" if cp < 0 else "pos"}">{cp:+.1f}%</span></td>'
            f'<td class="n">{e["ratio"]:.0f}倍</td><td class="n">{e["avgTO"]:,.1f}</td><td class="n">{e["TO"]:,.0f}</td></tr>')

LH = ('<tr><th>日付・銘柄</th><th>前日終値</th><th>高値（前日比）</th><th>終値（前日比）</th>'
      '<th>出来高（普段比）</th><th>普段の売買代金<br>百万円/日</th><th>当日の売買代金<br>百万円</th></tr>')
det = []
for m in reversed(MONTHS):
    es = sorted([e for e in KEPT if e["date"][:7] == m], key=lambda e: (e["date"], e["code"]), reverse=True)
    if not es:
        continue
    det.append(f'<details{" open" if m == "2026-11" else ""}><summary>{m[:4]}年{int(m[5:])}月　{len(es)}件</summary>'
               f'<div class="scroll"><table class="fx"><thead>{LH}</thead><tbody>{"".join(evrow(e) for e in es)}</tbody></table></div></details>')

f = [e for e in KEPT if e["code"] == "9423"][0]
apr = kc["2025-04"]
lead = (f"9423 フォーバルR の2026年11月19日（出来高が普段の{f['ratio']:.0f}倍、高値+{(f['h']/f['pc']-1)*100:.1f}%まで吹き上げて終値{(f['c']/f['pc']-1)*100:.1f}%）を"
        f"<b>口座乗っ取りによる相場操縦</b>と仮定し、同じ形の動きを東証の全銘柄で2025年1月から数えた。開示のない日に限ると全部で{len(KEPT)}件。"
        f"<b>2025年4月が{apr}件</b>と突出し、ほかの月はおおむね15〜50件（中央値{median:.1f}件）。")

CSS2 = """
details{margin:10px 0;border:1px solid var(--line);border-radius:3px;background:var(--surface)}
summary{cursor:pointer;padding:8px 14px;font-weight:700}
.scroll{overflow-x:auto}
figure{margin:18px 0}
.legend{font-size:12.5px;color:var(--ink-2)}
.legend i{display:inline-block;width:11px;height:11px;margin:0 4px 0 12px;vertical-align:-1px}
footer{margin-top:56px;font-size:12px;color:var(--ink-3)}
"""

page = f"""<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>口座乗っ取り型の急騰は月に何回あったか</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
{CSS}
{CSS2}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div class="eyebrow">相場操縦の疑い・{D['made']} 時点</div>
  <h1>口座乗っ取り型の急騰は月に何回あったか</h1>
  <p class="sub">{lead}</p>
</header>

<section style="margin-top:0">
  <h2>月別の件数</h2>
  <p class="legend"><i style="background:var(--brass)"></i>開示がない日（集計の本体）<i style="background:var(--neg)"></i>そのうち突出した月<i style="background:var(--ink-3);opacity:.35"></i>当日か前日に開示があったので除いた分</p>
  <figure>{svg}</figure>
  <p class="small">棒の上の数字は開示がない日の件数。緑の点線は24ヶ月の中央値（{median:.1f}件）。2026年12月は22日まで。</p>
</section>

<section>
  <h2>読み方</h2>
  <ul>
    <li><b>2025年3〜5月が突出し、4月は{apr}件</b>。4月の中でも14〜24日に集中していて（下の表）、4月7〜9日の関税ショックで市場全体の出来高が増えた日ではない。</li>
    <li>この時期は証券口座の乗っ取りによる不正売買が大きく報じられた時期と重なる（報道や金融庁の数字は、この集計では確かめていない）。</li>
    <li><b>乗っ取りのない月でも15〜30件ほど出る</b>。この条件には仕手株や掲示板の煽りなど乗っ取り以外も入るので、乗っ取りの件数として見るなら「普段の水準を超えた分」で見るのが妥当。</li>
    <li>2026年10月の{kc['2026-10']}件はやや多めだが、乗っ取りかどうかはこのデータだけでは言えない。</li>
  </ul>
</section>

<section>
  <h2>月別の表</h2>
  <div class="scroll"><table class="fx"><thead><tr><th>月</th><th>件数（開示なし）</th><th>銘柄数</th><th>開示ありで除いた件数</th><th>除く前の件数</th></tr></thead><tbody>{mrows}</tbody></table></div>
  <h3>2025年3〜5月で件数が多かった日（上位10日、日付順）</h3>
  <div class="scroll"><table class="fx" style="max-width:360px"><thead><tr><th>日付</th><th>件数</th></tr></thead><tbody>{prow}</tbody></table></div>
</section>

<section>
  <h2>当てはまった全{len(KEPT)}件</h2>
  <p class="small">月ごとにたためます（2026年11月だけ開いた状態）。9423 フォーバルR の行は色をつけた。株価はYahoo日足（分割調整後）。当日の売買代金は終値×出来高の概算。時価総額は件数が多いので載せていない。</p>
  {"".join(det)}
</section>

<section>
  <h2>決め方</h2>
  <ul>
    <li><strong>出来高</strong>：その日の出来高が、直前20営業日の平均の<b>20倍以上</b>。</li>
    <li><strong>値動きの形</strong>：高値が前日終値より<b>10%以上</b>高く、終値でその上げ幅の<b>半分以上を吐き出した</b>（吹き上げ→吐き出し）。</li>
    <li><strong>対象</strong>：東証の普通株 約3,900銘柄（Yahooで日足が取れたもの、上場廃止した銘柄は入っていない）のうち、直前20営業日の平均売買代金が<b>1億円未満</b>の日。</li>
    <li><strong>材料の除外</strong>：前営業日の0時から当日15:30までに、株探の開示一覧に<b>適時開示が1件でもある日</b>は除いた（開示の種類は問わない。ガバナンス報告書のような軽いものでも除くので、件数は少なめに出る）。ニュースや掲示板の材料は除けていない。</li>
    <li>上の4つは本人が選んだ定義（1億円の線はClaudeの提案）。同じ銘柄が別の日にもう一度当てはまれば、それぞれ1件と数える。</li>
  </ul>
</section>

<footer>
  集計：Claude（{D['made']}、自動更新なし）。株価：Yahoo Finance 日足、開示：株探の銘柄別開示一覧。スクリプトはリポジトリの <code>kensho_nottori/</code>（fetch.py → screen.py → disc.py → final.py → results.json → build_page.py）。
</footer>
</div>
</body>
</html>
"""
open(os.path.join(ROOT, "docs", "kensho_nottori.html"), "w", encoding="utf-8").write(page)
print("ok", len(KEPT), median)
