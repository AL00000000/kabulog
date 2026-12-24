# -*- coding: utf-8 -*-
"""季節性トレードタブの「年末の売買」(docs/seasonal_nenmatsu.html) を作る。本人の依頼 2026-12-24。
数字は analyze.py / trade.py / check_beta.py / market.py の出力。銘柄一覧は trade.py が書く data/candidates_2026.csv。"""
import html, unicodedata
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
OUT = HERE.parent / "docs" / "seasonal_nenmatsu.html"
# market.py の「最速日 年別」: 年 -> (全銘柄, 大型, 小型・低流動) の平均騰落率%
Y = dict(zip(range(2004, 2026), zip(
    [.60, .82, .40, 1.56, 1.06, .80, .20, .02, 1.10, 2.45, 1.49, 1.27, .93, 1.29, 2.77, .74, 1.64, 1.33, .58, .99, 1.22, .83],
    [.64, 1.25, .17, 1.41, 1.31, .88, -.07, -.22, 1.46, 1.88, .95, .81, .53, .55, 1.50, .46, 1.75, .30, -.38, .14, 1.15, .42],
    [.60, .62, .55, 1.82, 1.10, .71, .27, .14, 1.47, 2.99, 1.93, 1.87, 1.23, 1.70, 3.47, .99, 1.83, 2.22, 1.18, 1.44, 1.52, 1.05])))
s = lambda v: f"{v:+.2f}".replace("-", "−")


def table(head, rows, hl=()):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join(f'<tr{" class=hl" if i in hl else ""}>' + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for i, r in enumerate(rows))
    return f'<div class="scroll"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def chart():
    W, H, L, T, B = 880, 280, 50, 24, 60
    top, ph, step = 3.0, H - T - B, (W - L - 6) / len(Y)
    y = lambda v: T + ph * (1 - v / top)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="最速日の全銘柄平均の騰落率。2004年から2025年まで22年すべてプラス">']
    for v in (0, 1, 2, 3):
        o.append(f'<line x1="{L}" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="{"ax" if v == 0 else "gr"}"/><text x="{L-6}" y="{y(v)+4:.1f}" text-anchor="end">{"+" if v else ""}{v}%</text>')
    for i, (yr, (a, b, c)) in enumerate(Y.items()):
        x, w = L + step * i + 7, step - 14
        r = min(4, y(0) - y(a))
        o.append(f'<path class="bar" d="M{x:.1f} {y(0):.1f}V{y(a)+r:.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{w-2*r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}V{y(0):.1f}z"/>')
        if yr in (2011, 2018, 2025):
            o.append(f'<text class="v" x="{x+w/2:.1f}" y="{y(a)-6:.1f}" text-anchor="middle">{s(a)}</text>')
        o.append(f'<text x="{x+w/2:.1f}" y="{y(0)+20:.1f}" text-anchor="middle">{str(yr)[2:]}</text>')
        o.append(f'<rect class="hit" tabindex="0" x="{L+step*i:.1f}" y="{T}" width="{step:.1f}" height="{ph+20}" data-t="{yr}年　全銘柄 {s(a)}%／大型 {s(b)}%／小型・低流動 {s(c)}%"/>')
    for a, b, n in ((2004, 2012, "NISAなし"), (2013, 2022, "旧NISA"), (2023, 2025, "新NISA枠")):
        x1, x2 = L + step * (a - 2004) + 5, L + step * (b - 2003) - 5
        o.append(f'<line class="ax" x1="{x1:.1f}" x2="{x2:.1f}" y1="{H-30}" y2="{H-30}"/><text x="{(x1+x2)/2:.1f}" y="{H-7}" text-anchor="middle">{n}</text>')
    return "".join(o) + "</svg>"


def cands():
    d = pd.read_csv(HERE / "data" / "candidates_2026.csv", encoding="utf-8-sig", dtype={"code": str})
    rows = [[r.code, html.escape(unicodedata.normalize("NFKC", r["name"])), r.mkt, f"{r.cap:.0f}", f"{r.tv:.2f}", f"{r.mr:.1f}", f"{r.to:.0f}", f"{r.sd:.1f}",
             "—" if pd.isna(r.ytd) else f'<span class="{"pos" if r.ytd > 0 else "neg"}">{r.ytd:+.0f}</span>'.replace("-", "−")] for _, r in d.iterrows()]
    return len(d), table(["コード", "銘柄", "市場", "時価総額(億円)", "売買代金(億円/日)", "信用買い残÷株数%", "年率回転率%", "値動きSD%", "年初来%"], rows).replace('class="scroll"', 'class="scroll tall names"')


CSS = """
:root{color-scheme:dark;--bg:#0a0f1c;--surface:#101830;--s2:#16203c;--line:#1e2a48;--soft:#17203a;--ink:#dbe4f5;--ink2:#9fb0cd;--ink3:#8294b4;--brass:#ffd166;--pos:#4da3ff;--neg:#ff5b6a;--bar:#3987e5}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font:15px/1.85 "Zen Kaku Gothic New","Hiragino Kaku Gothic ProN","Yu Gothic",system-ui,sans-serif;margin:0;scrollbar-color:#33436b var(--bg)}
.wrap{max-width:1000px;margin:0 auto;padding:18px 16px 48px}
h1,h2{font-family:"Shippori Mincho B1","Yu Mincho",serif;line-height:1.4;margin:0}
h1{font-size:28px}h2{font-size:20px;margin:40px 0 10px;padding-bottom:8px;border-bottom:1px solid var(--line)}
h3{font-size:15.5px;margin:22px 0 6px}
p{margin:10px 0}ul{padding-left:1.2em;margin:8px 0}li{margin:5px 0}
.sm{font-size:13px;color:var(--ink3)}
.box{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--brass);padding:12px 18px;margin:16px 0}
.scroll{overflow:auto;border:1px solid var(--line);margin:12px 0;scrollbar-color:#33436b var(--surface)}
.tall{max-height:60vh}
table{border-collapse:collapse;width:100%;font-size:13.5px;background:var(--surface)}
th,td{padding:7px 11px;text-align:right;border-bottom:1px solid var(--soft);white-space:nowrap;font-variant-numeric:tabular-nums}
th{background:var(--s2);color:var(--ink2);font-size:12px;position:sticky;top:0;white-space:normal}
th:first-child,td:first-child{text-align:left;white-space:normal}.names td:nth-child(2){white-space:normal}
.txt td,.txt th{text-align:left;white-space:normal}.names td:nth-child(-n+3),.names th:nth-child(-n+3){text-align:left}
tr.hl td{background:var(--s2);font-weight:700}
.pos{color:var(--pos)}.neg{color:var(--neg)}a{color:var(--pos)}
summary{cursor:pointer;color:var(--brass);padding:6px 0}
figure{margin:14px 0;overflow-x:auto}figure svg{display:block;width:100%}
svg text{fill:var(--ink3);font-size:12px}svg .v{fill:var(--ink)}.gr{stroke:var(--soft)}.ax{stroke:#3a4a70}.bar{fill:var(--bar)}
.hit{fill:transparent;outline:none}.hit:hover,.hit:focus{fill:rgba(255,255,255,.07)}
#tip{min-height:1.9em;font-size:13.5px;color:var(--ink2);margin:0}
@media(max-width:620px){svg text{font-size:21px}th,td{padding:6px 4px;font-size:11.5px}th{font-size:10.5px}.names th,.names td{padding:5px 2px;font-size:10px}.wrap{padding:12px 12px 40px}h1{font-size:23px}h2{font-size:18px}.txt td,.txt th{padding:7px 8px}}
"""

n, cand = cands()
txt = lambda t: t.replace('class="scroll"', 'class="scroll txt"')
page = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>年末の売買</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap">
<style>{CSS}</style></head><body><div class="wrap">
<h1>年末の売買</h1>
<p class="sm">2026-12-24掲載・自動更新なし。最速日（翌年のNISA枠で買える最初の日）に株は上がるのか、どの株が上がるのか、いつ買っていつ売るのか。</p>

<div class="box"><b>結論</b><ul>
<li><b>最速日は、2004〜2025年の22年すべてで全銘柄平均が上がった。</b>2026年は<b>12月29日（火）</b>。</li>
<li>小型・低流動・個人人気の株は、2023〜2025年の3回とも全銘柄平均をさらに上回った（平均+0.92ポイント）。</li>
<li>理由は<b>NISAの買いより、損出し売りが前日で終わること</b>の方がデータに合う。NISAの上乗せを示す証拠はない。</li>
<li>5営業日前から買っても、前日の引けで買うより有利とは言えない。</li>
<li>2025年は先回りの買いと翌日の下げが初めて両方出た。1回だけなので、傾向とはまだ言えない。</li>
</ul></div>

<h2>1. 最速日とは</h2>
<p>受渡日が翌年になる最初の約定日。今の制度（約定から2営業日後に受渡し）では、大納会から数えて2営業日目、つまり大納会の前日にあたる。</p>
<p>過去は2023-12-28、2024-12-27、2025-12-29。<b>2026年は12月29日（火）で、前日の引けは12月28日（月）</b>。同じ日に3つのことが重なる。</p>
<ul><li>翌年のNISA枠で買えるようになる</li><li>12月末の配当・優待の権利が落ちる</li><li>年内の損出し売りが、前日で終わっている</li></ul>

<h2>2. 相場全体：22年すべて上昇</h2>
<p>最速日の全銘柄平均の騰落率。普段の日は平均+0.02%で、上がる日は56%しかない。22年続けて上がるのは、偶然なら100万回に数回。</p>
<figure>{chart()}</figure><p id="tip">棒に触れると、その年の大型・小型の数字も出ます。</p>
<details><summary>年ごとの数字を表で見る</summary>{table(["年", "全銘柄%", "大型（1000億円〜）%", "小型・低流動%"], [[k, *map(s, v)] for k, v in Y.items()])}</details>
{table(["期間の平均", "全銘柄%", "大型%", "小型・低流動%"], [["2004〜12年（NISAなし）", "+0.73", "+0.76", "+0.81"], ["2013〜18年", "+1.70", "+1.04", "+2.20"], ["2019〜22年", "+1.08", "+0.53", "+1.55"], ["2023〜25年（新NISA枠）", "+1.01", "+0.57", "+1.34"]])}

<h2>3. なぜ上がるのか</h2>
{txt(table(["考えられる要因", "判定", "データ"], [
["損出し売りの終わり", "<b>いちばん合う</b>", "NISAが無かった2004〜12年も9年すべて上昇。小型・低流動では、年初来で大きく下げた2割が+1.05、上位4割は+0.04（全銘柄平均との差）"],
["海外勢の休暇による薄商い", "増幅役", "年末最終週の海外の売買は10〜11月の約65%。ただし薄商いは3日前から続くのに、はっきり上がるのは最速日"],
["値動きの感応度の上昇", "小型だけ、当日だけ", "同じ売買代金あたりの値動きは小型で普段の1.15倍（前後の日は約0.7〜0.8倍）、大型は1.00倍"],
["個人のNISAの買い", "上乗せの証拠なし", "枠が増えた2023年以降の上昇は、2019〜22年と同じかやや小さい。NISAでよく買われる大型株は3回とも平均を下回った"]]))}
<p>個人は2024年12月23〜27日の週、グロース市場で売買代金の6.8%、プライムで10.7%にあたる額を売り越した。最速日の後の12月30日は+0.4%と+0.2%。買いが殺到したのではなく、<b>大きな売りが止まった</b>形に見える。</p>
<p>「損出し売りが止まり、薄商いの中で小型株が大きく反応する」という説明がいちばん合う。<span class="sm">（AIの解釈。因果の証明ではない）</span></p>

<h2>4. どの株が上がるのか</h2>
<h3>探し方（最速日の11営業日前までの数字だけで決める）</h3>
{txt(table(["段階", "数字", "基準"], [
["小型", "時価総額", "300億円未満"], ["低流動", "1日の売買代金の60日中央値", "500万〜2億円"], ["除外", "12月末に権利が落ちる銘柄", "配当の分だけ下がるため"],
["個人人気①", "信用買い残÷発行済株式数", "多いほど上位"], ["個人人気②", "1日の出来高の60日中央値×245÷発行済株式数（年率回転率）", "高いほど上位"], ["個人人気③", "日々の値動きの標準偏差（60日）", "大きいほど上位"]]))}
<p>①〜③の順位の平均を「個人人気スコア」とし、上位2割を該当とした。</p>
<h3>結果（全銘柄平均との差、ポイント。2023〜25年の平均）</h3>
{table(["条件", "前5〜2日", "前日", "最速日", "翌日", "2日後", "3〜7日後"], [
["大型（1000億円〜）", "+0.20", "+0.14", "−0.44", "−0.39", "−0.32", "+0.33"],
["小型・低流動", "−0.22", "+0.04", "+0.33", "+0.15", "+0.18", "−0.28"],
["　＋グロース", "−1.25", "+0.19", "+1.04", "+0.16", "+0.29", "−0.15"],
["　＋信用買い残÷株数 上位2割", "−0.97", "+0.13", "+0.92", "+0.16", "+0.54", "+0.14"],
["　＋個人人気スコア 上位2割", "−0.76", "+0.15", "+0.92", "−0.06", "+0.58", "−0.10"],
["　＋年初来の下落が大きい2割", "−1.16", "+0.46", "+1.05", "+0.15", "+0.31", "−0.02"]], hl=(4,))}
<p>理屈に合う狙いは<b>年初来で大きく下げ、損出しで売られた小型株</b>。ただしその上振れは2023年+1.72、2024年+1.15、2025年+0.26と縮んでいる。</p>

<h2>5. いつ買って、いつ売るか</h2>
<p>個人人気スコア上位2割の平均騰落率（%、相場全体の動きを含む、コストを引く前）。</p>
{table(["年", "5日前引け→当日引け", "前日引け→当日引け", "当日寄り→当日引け", "当日寄り→翌日引け"], [
["2023", "+2.76", "+2.04", "+1.98", "+2.09"], ["2024", "+2.07", "+2.06", "+1.46", "+2.70"], ["2025", "+3.88", "+1.70", "+1.12", "+0.01"], ["平均", "+2.90", "+1.93", "+1.52", "+1.60"]], hl=(3,))}
<ul>
<li><b>5営業日前に買う利点は確認できない。</b>利益は大きく見えるが、増えた分は相場全体の上昇。全銘柄平均との差で比べると+0.91で、前日買いの+0.92と変わらない。2018年は最速日までの約1週間で中央値が約10%下げた。</li>
<li>寄り天（寄り付きが高値で、引けにかけて下がる形）は3回とも無かった。</li>
<li>該当株の+1.93%のうち、どこまでが年末特有の上昇かは<b>+0.5〜+1.9の間</b>としか言えない。</li></ul>
<h3>売買コスト</h3>
<ul>
<li>手数料がゼロでも、買値と売値の差（スプレッド）がかかる。該当株では<b>往復で約0.84%</b>（日足からの推定）。ザラ場の成行で売買すると、年末特有の上昇が+0.5%程度だった場合は残らない。</li>
<li><b>引けの板寄せで売買すれば、スプレッドはかからない。</b>残るのは自分の注文で値段が動く分で、薄い株ほど大きい。実際の額は測っていない。</li></ul>

<h2>6. 同じことを考える人がいたら</h2>
<p>同じ仕込みと同じ売り方をする人が増えると、上昇は前倒しになり、当日や翌日に下がりやすくなる。</p>
{table(["年", "前5〜2日", "最速日", "翌日", "3〜7日後"], [["2023", "−2.06", "+1.05", "−0.14", "−1.86"], ["2024", "−1.31", "+0.83", "+0.70", "−0.42"], ["2025", "+1.09", "+0.88", "−0.75", "+1.96"]], hl=(2,))}
<p class="sm">個人人気スコア上位2割と、全銘柄平均との差（ポイント）</p>
<ul>
<li>2025年は初めて事前に買われ、翌日に上振れの大半を失った。先回りが増えた形と合うが、まだ1回だけ。</li>
<li><b>Xの投稿</b>（2026-12-24に約40通りの語で検索。さかのぼれたのは11月25日頃まで）：「小型株をNISA最速日狙いで先回りする」投稿は見つからなかった。</li>
<li>「12月29日から来年の枠」という日付は広く知られ、<a href="https://x.com/takafumiaoki001/status/2134936870694027561" target="_blank" rel="noopener">29日からNISAの買いが入る</a>、<a href="https://x.com/kabu_capstrat/status/2129861308132753688" target="_blank" rel="noopener">損出しの後にNISAの買い</a>という投稿はある。</li>
<li>鍵アカウント、Discord、有料サロンは見えないので、先回りがいないとは言えない。</li></ul>

<h2>7. 2026年に条件に当てはまる{n}銘柄</h2>
<p>12月23日の終値時点。<b>買いの推奨ではなく、4の条件に機械的に当てはまる銘柄の一覧</b>。個人人気スコアの高い順。</p>
<details><summary>{n}銘柄を見る</summary>{cand}</details>

<h2>8. この検証の限界</h2>
<ul>
<li>新NISAの枠での最速日は3回しかない。条件どうしの細かい優劣は決められない。</li>
<li>上場廃止になった銘柄が抜けている。時価総額は今の株数で計算した概算。</li>
<li>投資家ごとの売買は週単位でしか分からず、最速日だけを取り出せない。NISAの買いが、ほかの個人の売りに隠れている可能性は残る。</li>
<li>各群の平均は、上下1%の極端な値を丸めて計算した。</li></ul>
</div>
<script>
const tip=document.getElementById('tip');
document.querySelectorAll('.hit').forEach(r=>['pointerenter','focus','click'].forEach(e=>r.addEventListener(e,()=>{{tip.textContent=r.dataset.t}})));
</script></body></html>"""
OUT.write_text(page, encoding="utf-8", newline="\n")
print(OUT, len(page), n)
