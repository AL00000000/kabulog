"""results.json から docs/kensho_ipo3m.html を作る。使い方: python kensho_ipo3m/build_page.py
上場日が「作成日の約3ヶ月前(91日前)」より前の行は「参考」として薄く出し、平均には入れない(3ヶ月後の欄を埋めるために残している)。"""
import datetime as dt, html, json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
CSS = open(os.path.join(HERE, "style.css"), encoding="utf-8").read()
HOR = ["1週間後", "2週間後", "1ヶ月後", "2ヶ月後", "3ヶ月後", "直近"]
made = dt.date.fromisoformat(D["made"])
cut = (made - dt.timedelta(days=91)).isoformat()
rows = D["rows"]
priced = [r for r in rows if r.get("first")]
nopx = [r for r in rows if not r.get("first")]
main = [r for r in priced if r["listed"] >= cut]
ref = [r for r in priced if r["listed"] < cut]


def pct(v, pt=False):
    return "—" if v is None else f"{v*100:+.1f}{'pt' if pt else '%'}"


def cls(v):
    return "" if v is None else ("pos" if v > 0 else "neg" if v < 0 else "")


def stats(group, h):
    xs = [r["res"][h] for r in group if r["res"].get(h) and r["res"][h]["g"] is not None]
    if not xs:
        return None
    ip = [x["ret"] for x in xs]
    g = [x["g"] for x in xs]
    return dict(n=len(xs), mean=st.mean(ip), med=st.median(ip), g=st.mean(g),
                beat=sum(x["ret"] > x["g"] for x in xs) / len(xs), up=sum(x["ret"] > 0 for x in xs) / len(xs))


def summary(group, label):
    S = {h: stats(group, h) for h in HOR}
    def line(name, f, c=""):
        return f'<tr class="{c}"><td>{name}</td>' + "".join(
            '<td class="n small">—</td>' if S[h] is None else f'<td class="n {cls(f(S[h])) if c != "g" else ""}">{pct(f(S[h]), "差" in name) if "割合" not in name else f"{f(S[h])*100:.0f}%"}</td>'
            for h in HOR) + "</tr>"
    head = f'<tr><th>{label}</th>' + "".join(f"<th>{h}</th>" for h in HOR) + "</tr>"
    body = (line("IPO 平均", lambda s: s["mean"]) + line("IPO 中央値", lambda s: s["med"])
            + line("グロース250（同じ期間の平均）", lambda s: s["g"], "g")
            + line("差（IPO平均−グロース250）", lambda s: s["mean"] - s["g"])
            + line("グロース250を上回った割合", lambda s: s["beat"])
            + '<tr><td class="small">件数</td>' + "".join(f'<td class="n small">{"—" if S[h] is None else S[h]["n"]}</td>' for h in HOR) + "</tr>")
    return head, body, S


def cell(r, h):
    x = r["res"].get(h)
    if not x:
        return '<td class="n small">まだ</td>'
    w = " w" if x["g"] is not None and x["ret"] < x["g"] else ""
    return (f'<td class="n"><span class="{cls(x["ret"])}">{pct(x["ret"])}</span>'
            f'<span class="gv{w}">G {pct(x["g"])}</span></td>')


def row(r, c=""):
    cap = "—" if r["cap_oku"] is None else f'{r["cap_oku"]:,.1f}億円'
    tv = "—" if r["turnover_mil"] is None else (f'{r["turnover_mil"]/100:,.1f}億円' if r["turnover_mil"] >= 100 else f'{r["turnover_mil"]:,.0f}百万円')
    ov = "" if r.get("first_vs_offer") is None else f'公開{r["offer"]:,.0f}→初値{r["first"]:,.0f}（{pct(r["first_vs_offer"])}）'
    return (f'<tr class="{c}"><td><b>{r["code"]}</b> <span class="nm">{html.escape(r["name"])}</span>'
            f'<span class="meta">上場 {r["listed"]}・初値日 {r["first_date"]}</span>'
            f'<span class="meta">{ov}</span>'
            f'<span class="meta">時価総額 {cap}・売買代金 {tv}（{D["made"]}）</span></td>'
            + "".join(cell(r, h) for h in HOR) + "</tr>")


sh, sb, S = summary(main, f"上場 {cut[5:].replace('-', '/')}〜 の{len(main)}社")
rh, rb, _ = summary(ref, f"参考：{ref[0]['listed'][5:].replace('-','/') if ref else ''}〜{cut[5:].replace('-','/')}前 の{len(ref)}社")
g1 = S["1ヶ月後"]
lead = ""
if g1:
    lead = (f"初値で買って1ヶ月後、{g1['n']}社の平均は{pct(g1['mean'])}（中央値{pct(g1['med'])}）、同じ期間のグロース250は平均{pct(g1['g'])}。"
            f"グロース250を上回ったのは{g1['beat']*100:.0f}%。")
w = S["1週間後"]
if w:
    lead += f"1週間後でも平均{pct(w['mean'])}対グロース250 {pct(w['g'])}（上回り{w['beat']*100:.0f}%）。"

thead = '<tr><th>銘柄</th>' + "".join(f"<th>{h}</th>" for h in HOR) + "</tr>"
body = "".join(row(r) for r in sorted(main, key=lambda r: r["listed"], reverse=True))
refbody = "".join(row(r, "ref") for r in sorted(ref, key=lambda r: r["listed"], reverse=True))
nolist = "、".join(f'{r["code"]} {html.escape(r["name"])}（{r["listed"]}）' for r in nopx)


# ---- 公募割れ→公募価格に戻った銘柄 ----
K = json.load(open(os.path.join(HERE, "kobowari.json"), encoding="utf-8"))
back = [r for r in K["rows"] if r.get("back")]
never = [r for r in K["rows"] if not r.get("back")]
kh, kb, KS = summary(back, f"公募価格に戻った{len(back)}社")


def krow(r):
    cap = "—" if r.get("cap_oku") is None else f'{r["cap_oku"]:,.1f}億円'
    tv = "—" if r.get("turnover_mil") is None else (f'{r["turnover_mil"]/100:,.1f}億円' if r["turnover_mil"] >= 100 else f'{r["turnover_mil"]:,.0f}百万円')
    c = "" if r["listed"] >= cut else ""
    tag = '<span class="badge i">ここ3ヶ月</span>' if r["listed"] >= cut else ""
    return (f'<tr><td>{tag}<b>{r["code"]}</b> <span class="nm">{html.escape(r["name"])}</span>'
            f'<span class="meta">上場 {r["listed"]}・公開{r["offer"]:,.0f}→初値{r["first"]:,.0f}（{pct(r["first"]/r["offer"]-1)}）</span>'
            f'<span class="meta">戻った日 {r["back"]}（初値日から{r["back_days"]}営業日）終値{r["back_close"]:,.0f}</span>'
            f'<span class="meta">時価総額 {cap}・売買代金 {tv}（{D["made"]}）</span></td>'
            + "".join(cell(r, h) for h in HOR) + "</tr>")


kbody = "".join(krow(r) for r in sorted(back, key=lambda r: r["back"], reverse=True))
nev = "、".join(f'{r["code"]} {html.escape(r["name"])}（{pct(r["last"]/r["offer"]-1)}）' for r in sorted(never, key=lambda r: r["listed"], reverse=True))
k3 = [r for r in back if r["listed"] >= cut]
KSEC = f"""
<section>
  <h2>公募割れから公募価格に戻った株のその後</h2>
  <p class="lead">初値が公開価格を下回った（公募割れ）IPOのうち、その後<b>終値で公開価格以上に戻った</b>銘柄だけを分母にして、戻った日の終値から1週間〜3ヶ月後までの騰落率を、同じ期間のグロース250と並べました。</p>
  <p class="small">ここ3ヶ月の上場だけだと戻ったのは{len(k3)}社しかないので、株ログが持っているIPO一覧（{min(v['listed'] for v in json.load(open(os.path.join(ROOT,'docs','data_lockup','lockup.json'),encoding='utf-8'))['stocks'].values())}以降の上場、初値が取れた{K['n_priced']}社）まで広げています。公募割れは{K['n_ware']}社、そのうち公開価格に戻ったのは{len(back)}社（{len(back)/K['n_ware']*100:.0f}%）。「ここ3ヶ月」の印はこのページの上の表と同じ期間の上場。</p>
  <div class="sbox">
  <div class="stick"><p class="cap">比較：グロース250（同じ期間＝戻った日の終値→各時点の終値）。この節の表を送っても、この帯は上に残ります。</p>
  <div class="scroll" style="margin:0"><table class="fx">{{COLS}}<thead>{kh}</thead><tbody>{kb}</tbody></table></div></div>
  <p class="small">各マスの上が戻った日の終値からの騰落率、下の青字「G」が同じ期間のグロース250（戻った日の終値から）。<b>太字のG</b>はグロース250に負けた所。戻った日が新しい順。</p>
  <div class="scroll main"><table class="fx">{{COLS}}<thead>{{thead}}</thead><tbody>{kbody}</tbody></table></div>
  </div>
  <p class="small">戻っていない{len(never)}社（{D['made']}の終値の公開価格比）：{nev}</p>
  <ul>
    <li><strong>戻った日</strong>：初値日以降で初めて<b>終値</b>が公開価格以上になった日（場中に一瞬超えただけの日は数えない）。初値日の終値で上回った銘柄はその日。</li>
    <li><strong>基準</strong>：戻った日の終値（その日の大引けで買った想定）。1週間後＝5営業日後…3ヶ月後＝60営業日後の終値。</li>
    <li>9社しかないので、平均は1社（例：パワーエックスの3ヶ月後+266%）で大きく動きます。中央値と「上回った割合」も見てください。上場廃止になった銘柄は一覧に無いので入っていません。</li>
  </ul>
</section>
"""

COLS = '<colgroup><col class="c0">' + '<col>' * len(HOR) + '</colgroup>'
page = f"""<!doctype html>
<html lang="ja" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ここ3ヶ月のIPO 初値からの騰落率</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
{CSS}
</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div class="eyebrow">IPO・{D['made']} 時点</div>
  <h1>ここ3ヶ月のIPO 初値からの騰落率</h1>
  <p class="sub">{lead}</p>
</header>

<div class="sbox">
<div class="stick">
  <p class="cap">比較：グロース250（同じ期間＝各銘柄の初値日の始値→各時点の終値）。下の表を送っても、この帯は上に残ります。</p>
  <div class="scroll" style="margin:0"><table class="fx">{COLS}<thead>{sh}</thead><tbody>{sb}</tbody></table></div>
</div>

<section style="margin-top:18px">
  <p class="small">各マスの上がIPO（初値→その日の終値）、下の青字「G」が同じ期間のグロース250。<b>太字のG</b>はグロース250に負けた所。新しい上場順。</p>
  <div class="scroll main"><table class="fx">{COLS}<thead>{thead}</thead><tbody>{body}</tbody></table></div>
</section>
</div>

{KSEC.replace("{COLS}", COLS).replace("{thead}", thead)}

<section>
  <h2>3ヶ月後まで出ている、少し前のIPO（参考）</h2>
  <p class="small">「ここ3ヶ月」の上場だとまだ3ヶ月後（60営業日後）が来ていないので、その直前に上場した銘柄を参考として載せます。上の平均には入れていません。</p>
  <div class="scroll"><table class="fx">{COLS}<thead>{rh}</thead><tbody>{rb}</tbody></table></div>
  <div class="scroll main"><table class="fx">{COLS}<thead>{thead}</thead><tbody>{refbody}</tbody></table></div>
</section>

<section>
  <h2>決め方</h2>
  <ul>
    <li><strong>対象</strong>：ipokiso.com の一覧（株ログのロックアップ表示で使っている lockup.json）で、上場日が {cut} 以降の銘柄。REIT・インフラファンドも一覧にあれば含めます。</li>
    <li><strong>初値</strong>：株探の日足で最初に売買が成立した日（初値日）の始値。上場日に寄らなかった銘柄は寄った日が初値日です。</li>
    <li><strong>期間</strong>：1週間後＝初値日から5営業日後、2週間後＝10、1ヶ月後＝20、2ヶ月後＝40、3ヶ月後＝60営業日後の終値。「直近」は {D['made']} の終値（場中に作った場合はその時点の値）。</li>
    <li><strong>グロース250</strong>：株探の指数日足。初値日の<b>始値</b>から、同じ日付の終値まで。</li>
    <li><strong>時価総額・売買代金</strong>：株探の銘柄ページ（{D['made']} 時点、売買代金はその日の値）。</li>
    <li>株価が取れなかった銘柄（上場延期・中止の可能性。未確認）：{nolist or 'なし'}</li>
    <li>手数料・配当は含みません。銘柄数が少ないので、平均は1銘柄の大きな動き（例：HiJoJo Partners の+75%）で大きく動きます。中央値も見てください。</li>
  </ul>
</section>

<footer>
  集計：Claude（{D['made']}、自動更新なし）。株価：株探 日足。スクリプトはリポジトリの <code>kensho_ipo3m/</code>（fetch.py → results.json → build_page.py）。
</footer>
</div>
<script>
// 固定した比較の帯の高さに合わせて、下の表の見出しをその直下に止める
function fit(){{document.querySelectorAll('.sbox').forEach(b=>b.style.setProperty('--stickh',b.querySelector('.stick').offsetHeight+'px'))}}
addEventListener('resize',fit);fit();
</script>
</body>
</html>
"""
open(os.path.join(ROOT, "docs", "kensho_ipo3m.html"), "w", encoding="utf-8").write(page)
print("ok", len(main), len(ref), len(nopx))
for h in HOR:
    print(h, S[h])
