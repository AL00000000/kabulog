# -*- coding: utf-8 -*-
"""季節性トレードタブの「年末の売買」(docs/seasonal_nenmatsu.html) を作る。本人の依頼 2026-12-24。
数字は analyze.py / trade.py / check_beta.py / market.py の出力。銘柄一覧は trade.py が書く data/candidates_2026.csv。"""
import json, unicodedata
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
    """7の銘柄表。並べ替えは画面側（JS）で行うので、数字だけを渡す"""
    R = pd.read_csv(HERE / "data" / "candidates_2026_ret.csv", dtype={"code": str}).set_index("code")
    a = pd.read_csv(HERE / "data" / "candidates_2026.csv", encoding="utf-8-sig", dtype={"code": str}); a["band"] = "300億円未満"
    d = pd.concat([a, pd.read_csv(HERE / "data" / "candidates_mid_2026.csv", encoding="utf-8-sig", dtype={"code": str})])
    I = pd.read_csv(HERE / "data" / "candidates_ipo_2026.csv", encoding="utf-8-sig", dtype={"code": str}); a1 = "直近1年のIPO"
    d = pd.concat([d, I.assign(band=a1), I[I.top].assign(band="IPOで流動性上位20%")]); FD = dict(zip(I.code, I["first"]))
    v = lambda x, k=0: None if pd.isna(x) else round(float(x), k)
    out = {}
    for b, g in d.groupby("band", sort=False):
        out[b] = [[unicodedata.normalize("NFKC", r["name"]), r.code, n, v(R.px[r.code], 1), v(r.cap), v(r.tv, 2), v(r.mr, 1), v(r.to), v(r.sd, 1),
                   *[v(R.at[r.code, k] * 100, 1) for k in ("m1", "m3", "m6", "y", "mx")], None if pd.isna(R.mx[r.code]) else str(R.mxd[r.code])[5:].replace("-", "/"), v(R.dd[r.code] * 100, 1), ("20" + FD[r.code][2:]).replace("-", "/") + "上場" if "IPO" in b else ("今年上場" if R.new[r.code] else "")]
                  for n, (_, r) in enumerate(g.iterrows(), 1)]
    return out


def idx():
    """2：指数ごとの最速日（indices_day.py の出力）"""
    J = json.loads((HERE / "data" / "indices_day.json").read_text(encoding="utf8")); Ys = [str(y) for y in range(2025, 2015, -1)]; t1, t2, get = [], [], {}
    for r in J["rows"]:
        v = [r["y"][y] for y in Ys if y in r["y"]]; m = lambda k: float(pd.Series([x[k] for x in v], dtype="float64").mean()); up = sum(x["day"] > 0 for x in v); get[r["k"]] = (up, len(v), m("day"))
        nm = r["name"].replace("→", "→<wbr>") + ("*" if r["dead"] else "")
        t1.append([nm, f"{up}/{len(v)}年", s(m("day")), s(r["oth"]), s(m("pre")), s(m("d1")), s(m("n1")), s(m("n2"))])
        t2.append([nm, *[f'<span class="{"pos" if r["y"][y]["day"] > 0 else "neg"}">{s(r["y"][y]["day"])}</span>' if y in r["y"] else "—" for y in Ys]])
    n = {y: x["day"] for y, x in J["rows"][0]["y"].items()}; old = [str(y) for y in range(2015, 2003, -1)]
    return dict(t1=table(["指数", "上がった年", "最速日の平均%", "12・1月のほかの日の平均%", "前5〜2日%", "前日%", "翌日%", "2日後%"], t1), t2=table(["指数", *Ys], t2),
                t3=table(["年", "日経平均%"], [[y, s(n[y])] for y in old]), n22=f"{sum(v > 0 for v in n.values())}/{len(n)}", g=get,
                t4=table(["", "年数", "前日終値→始値", "始値→終値", "終値→翌日始値", "翌日始値→終値"], [[e["name"], f'{e["n"]}年', *[f"{s(a)}<wbr>（{b}/{e['n']}）" for a, b in zip(e["m"], e["up"])]] for e in J["etf"]]))


def after():
    """5-2：最速日の後5営業日（after5.py の出力）"""
    J = json.loads((HERE / "data" / "after5.json").read_text(encoding="utf8")); Ys = [str(y) for y in range(2025, 2015, -1)]; D = [f"d{k}" for k in range(6)]; g = {}
    hd = ["最速日", "1日後", "2日後", "3日後", "4日後", "5日後", "1〜5日後の合計", "2018年を除く合計", "合計がプラスの年"]; c = lambda v: f'<span class="{"pos" if v > 0 else "neg"}">{s(v)}</span>'
    def row(n, y_):
        v = [y_[y] for y in Ys if y in y_]; m = lambda k, w=v: sum(x[k] for x in w) / len(w); e = [y_[y] for y in Ys if y in y_ and y != "2018"]
        g[n] = dict(cum=m("cum"), ex=m("cum", e), up=sum(x["cum"] > 0 for x in v), n=len(v)); return [*[c(m(k)) for k in D], c(m("cum")), c(m("cum", e)), f'{g[n]["up"]}/{len(v)}年']
    yr = lambda y_: [c(y_[y]["cum"]) if y in y_ else "—" for y in Ys]; ix = [(r["name"].replace("→", "→<wbr>") + ("*" if r["dead"] else ""), r) for r in J["idx"]]
    a = table(["銘柄", *hd, "普段の5日間"], [[n, *row(n, v), s(J["usual"][n]["mean"])] for n, v in J["g"].items()]); b = table(["銘柄", *Ys], [[n, *yr(v)] for n, v in J["g"].items()])
    return dict(a=a, b=b, i=table(["指数", *hd], [[n, *row(r["k"], r["y"])] for n, r in ix]), j=table(["指数", *Ys], [[n, *yr(r["y"])] for n, r in ix]), g=g, G=J["g"], U=J["usual"])


def ipo():
    """4-3：直近1年のIPO（ipo.py の出力）"""
    J = json.loads((HERE / "data" / "ipo.json").read_text(encoding="utf8")); T = pd.DataFrame(J["T"]); rows = []
    NM = {"直近1年のIPO": "直近1年のIPO 全部", "IPOで流動性が全体の上位20%": "うち流動性が全上場株の上位20%", "IPOの中で流動性上位20%": "うち流動性がIPOの中の上位20%", "IPOでそれ以外の80%": "うち残り80%", "IPO以外のグロース": "比較：IPO以外のグロース株", "IPO以外のグロースで流動性が全体の上位20%": "比較：同、流動性が全上場株の上位20%"}
    for k, nm in NM.items():
        q = T[T["条件"] == k].set_index("年"); n = q.loc[2023:2025]
        rows.append([nm, f"{n.n.mean():.0f}", *[s(n[c].mean()) for c in ("前5〜2", "前日", "当日計", "翌日", "2日後", "3〜7")], s(q.loc[2019:2022, "当日計"].mean()), s(q.loc[2016:2018, "当日計"].mean()), f'{int((q["当日計"] > 0).sum())}/{len(q)}年'])
    t1 = table(["条件", "銘柄数", "前5〜2日", "前日", "最速日", "翌日", "2日後", "3〜7日後", "2019〜22年の最速日", "2016〜18年の最速日", "上回った年"], rows, hl=(0,))
    A_, B_ = (T[T["条件"] == k].set_index("年") for k in list(NM)[:2]); U = J["usual"]["直近1年のIPO"]["pct"]
    t2 = table(["年", "IPO全部：騰落率%", "差", "普段の日と比べた位置", "当日寄り→翌日引け%", "流動性上位20%：銘柄数", "騰落率%", "差", "当日寄り→翌日引け%"],
               [[str(y), s(A_["絶対"][y]), s(A_["当日計"][y]), f"上位{U[str(y)]:.0f}%" if y >= 2019 else "—", s(A_["L_当日寄り→翌日引け"][y]), str(int(B_.n[y])), s(B_["絶対"][y]), s(B_["当日計"][y]), s(B_["L_当日寄り→翌日引け"][y])] for y in range(2025, 2015, -1)])
    g = lambda k, a, b: s(T[(T["条件"] == k) & T["年"].between(a, b)]["当日計"].mean()); c = lambda k: int((T[T["条件"] == k]["当日計"] > 0).sum()); K = list(NM)
    return dict(t1=t1, t2=t2, a=g(K[0], 2023, 2025), ac=c(K[0]), h=g(K[1], 2023, 2025), hc=c(K[1]), g=g(K[4], 2023, 2025), gc=c(K[4]), gh=g(K[5], 2023, 2025), ghc=c(K[5]))


def mid():
    """4-2：規模別の集計（midcap.py の出力）"""
    J = json.loads((HERE / "data" / "midcap.json").read_text(encoding="utf8")); T = pd.DataFrame(J["T"]); U = J["usual"]
    N = T[T["年"] >= 2023]; rows = []
    for b in T["帯"].unique():
        k = "人気3" if ((N["帯"] == b) & (N["条件"] == "人気3")).any() else "人気2"
        x, al = N[(N["帯"] == b) & (N["条件"] == k)], N[(N["帯"] == b) & (N["条件"] == "全部")]
        rows.append([b + ("" if k == "人気3" else "*"), f"{x.n.mean():.0f}", s(al["当日計"].mean()), *[s(x[c].mean()) for c in ("前5〜2", "前日", "当日計", "翌日", "2日後", "3〜7")], f'{(x["当日計"] > 0).sum()}/3年'])
    t1 = table(["時価総額", "銘柄数", "全部の株：最速日", "人気株：前5〜2日", "前日", "最速日", "翌日", "2日後", "3〜7日後", "最速日に上回った年"], rows, hl=(3,))
    M = T[T["帯"] == "500〜1000億円"].set_index(["年", "条件"]); r2 = []
    for y in range(2025, 2012, -1):
        q = M.loc[(y, "人気3" if y >= 2023 else "人気2")]
        r2.append([y, s(q["絶対"]), s(M.loc[(y, "全部"), "当日計"]), s(q["前5〜2"]), s(q["当日計"]), s(q["翌日"]), f'上位{U["500〜1000億円|人気2"]["pct"][str(y)]:.0f}%' if y >= 2019 else "—"])
    t2 = table(["年", "人気株の騰落率%", "全部の株（差）", "人気株：前5〜2日（差）", "最速日（差）", "翌日（差）", "普段の日と比べた位置"], r2)
    L = [[str(y), *[s(M.loc[(y, "人気3"), "L_" + c]) for c in ("5日前引け→当日引け", "前日引け→当日引け", "当日寄り→当日引け", "当日寄り→翌日引け")]] for y in (2023, 2024, 2025)]
    m3 = M.xs("人気3", level=1); L.append(["平均", *[s(m3["L_" + c].mean()) for c in ("5日前引け→当日引け", "前日引け→当日引け", "当日寄り→当日引け", "当日寄り→翌日引け")]])
    t3 = table(["年", "5日前引け→当日引け", "前日引け→当日引け", "当日寄り→当日引け", "当日寄り→翌日引け"], L, hl=(3,))
    old = M.xs("人気2", level=1)["当日計"]
    return dict(t1=t1, t2=t2, t3=t3, abs=s(m3["絶対"].mean()), ex=s(m3["当日計"].mean()), rest=s(M.xs("人気3以外", level=1)["当日計"].mean()), old=s(old.loc[2019:2022].mean()), oldn=int((old.loc[2019:2022] > 0).sum()), old2=s(old.loc[2013:2018].mean()), spr=f'{m3["spr"].mean():.1f}')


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
th:first-child,td:first-child{text-align:left;white-space:normal}
.txt td,.txt th{text-align:left;white-space:normal}
tr.hl td{background:var(--s2);font-weight:700}
.pos{color:var(--pos)}.neg{color:var(--neg)}a{color:var(--pos)}
summary{cursor:pointer;color:var(--brass);padding:6px 0}
figure{margin:14px 0;overflow-x:auto}figure svg{display:block;width:100%}
svg text{fill:var(--ink3);font-size:12px}svg .v{fill:var(--ink)}.gr{stroke:var(--soft)}.ax{stroke:#3a4a70}.bar{fill:var(--bar)}
.hit{fill:transparent;outline:none}.hit:hover,.hit:focus{fill:rgba(255,255,255,.07)}
.nav{font-size:14px;margin:0 0 12px}.nav a,.nav b{display:inline-block;padding:4px 12px;border:1px solid var(--line);margin-right:6px;text-decoration:none}.nav b{border-color:var(--brass);color:var(--brass)}
.names table{width:max-content;min-width:100%;border-collapse:separate;border-spacing:0}.names th{cursor:pointer;user-select:none;min-width:62px;max-width:96px;line-height:1.4;z-index:1}.names th:hover,.names th.on{color:var(--brass)}
.names th:first-child,.names td:first-child{position:sticky;left:0;width:190px;min-width:190px;max-width:190px;background:var(--surface);border-right:1px solid var(--line);white-space:normal;line-height:1.35}.names th:first-child{background:var(--s2);z-index:3}
.names td:first-child .sub{color:var(--ink3);font-size:11px}.names tbody tr:hover td{background:var(--s2)}
.bt button{font:inherit;font-size:13px;padding:4px 12px;margin:0 6px 6px 0;background:var(--surface);color:var(--ink2);border:1px solid var(--line);cursor:pointer}.bt button[aria-pressed=true]{border-color:var(--brass);color:var(--brass)}
h4{font-size:14px;margin:18px 0 4px}
#tip{min-height:1.9em;font-size:13.5px;color:var(--ink2);margin:0}
@media(max-width:620px){.dense th,.dense td{padding:6px 1.5px;font-size:9.6px;letter-spacing:-.02em}.dense th{white-space:normal;line-height:1.35}.dense td:first-child{white-space:normal;line-height:1.3;padding-left:4px}.dense td:last-child,.dense th:last-child{padding-right:4px}svg text{font-size:21px}th,td{padding:6px 4px;font-size:11.5px}th{font-size:10.5px}.wrap{padding:12px 12px 40px}h1{font-size:23px}h2{font-size:18px}.txt td,.txt th{padding:7px 8px}.names th:first-child,.names td:first-child{width:112px;min-width:112px;max-width:112px}.names th{min-width:50px}.names th,.names td{padding:6px 6px}}
"""

LIST = cands(); n = len(LIST["300億円未満"]); Mi = mid(); Ip = ipo(); Ix = idx(); Af = after(); ag = lambda n: Af["g"][n]; a25 = lambda n, k: s(Af["G"][n]["2025"][k]); gx = lambda k: f"{Ix['g'][k][1]}年中{Ix['g'][k][0]}年"; ga = lambda k: s(Ix["g"][k][2])
txt = lambda t: t.replace('class="scroll"', 'class="scroll txt"')
page = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>年末の売買</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&display=swap">
<style>{CSS}</style></head><body><div class="wrap">
<p class="nav"><b>年末の売買</b><a href="./seasonal_daihakkai.html">大発会の始値と終値</a></p>
<h1>年末の売買</h1>
<p class="sm">2026-12-24掲載・自動更新なし。最速日（翌年のNISA枠で買える最初の日）に株は上がるのか、どの株が上がるのか、いつ買っていつ売るのか。</p>

<div class="box"><b>結論</b><ul>
<li><b>最速日は、2004〜2025年の22年すべてで全銘柄平均が上がった。</b>2026年は<b>12月29日（火）</b>。</li>
<li>小型・低流動・個人人気の株は、2023〜2025年の3回とも全銘柄平均をさらに上回った（平均+0.92ポイント）。</li>
<li><b>時価総額500〜1000億円の人気株も3回とも上回ったが、差は小さい</b>（平均{Mi["ex"]}ポイント）。普段の日にもよくある幅で、年末特有とは言えない（4-2）。</li>
<li><b>直近1年のIPOは10年中{Ip["ac"]}年で上回った（2023〜25年は平均{Ip["a"]}ポイント）。ただし、流動性の高いIPOに絞ると{Ip["h"]}ポイントで効果が消える</b>（4-3）。</li>
<li><b>最速日のあと5営業日も、小型・低流動は10年中{ag("小型・低流動")["up"]}年でプラス</b>。ただし2021年のように大きく負ける年がある（5-2）。</li>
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
<h3>指数ごとの最速日の騰落率</h3>
<p>上の「全銘柄平均」は、大きい会社も小さい会社も同じ重みで平均したもの。指数で見ると、<b>上がるのは小型と新興市場で、日経平均はほとんど当てにならない</b>。</p>
<ul>
<li><b>グロース250（旧マザーズ指数）は{gx("G250")}上昇、平均{ga("G250")}%。</b>小型株も{gx("SMALL")}、東証二部とJASDAQ指数もデータのある6年すべて上昇。</li>
<li><b>日経平均は{gx("N225")}しか上がっていない</b>（2004年からだと{Ix["n22"]}年）。平均{ga("N225")}%は、大きく上げた2020年と2024年の分。</li>
<li>今の市場区分では、グロースとスタンダードが4年すべて上昇、プライムは4年中{Ix["g"]["PRIME"][0]}年。</li></ul>
<h4>まとめ（2016〜25年）</h4>
<div class="dense">{Ix["t1"]}</div>
<h4>年ごと（最速日の騰落率%）</h4>
<div class="dense">{Ix["t2"]}</div>
<p class="sm">*は2022年4月に終わった指数。配当を含まない終値どうしの騰落率。多くは東証の月報の日ごとの値で、公開されている2016年分から。JPX日経400は連動ETF（1591）で代用。日経ジャスダック平均は2021年の分しか日ごとの値が手に入らなかった。</p>
<details><summary>日経平均の2004〜15年</summary>{Ix["t3"]}</details>
<h4>1日のどこで上がるか（平均%、カッコは上がった年）</h4>
<div class="dense">{Ix["t4"]}</div>
<p class="sm">グロース250のETFは2018年に上場したので8年分。<b>先回りと、その後の売り</b>：上げは始値から終値のあいだが中心で、翌日の日中は下げやすい。当日の引けで買うと、この売りに当たりやすい。</p>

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

<h2>4-2. 規模を広げて集計し直す（500〜1000億円が中心）</h2>
<p>4では300億円未満で売買代金2億円以下の株だけを見ていた。ここでは<b>売買代金の上限を外し、時価総額で6つに分けて</b>、それぞれの中で個人に人気の上位2割（信用買い残・回転率・値動きの順位の平均。4と同じ点数）を取った。</p>
<div class="dense">{Mi["t1"]}</div>
<p class="sm">2023〜25年の3回の平均。「銘柄数」以外の数字は、全銘柄平均との差（ポイント）。人気株は各規模の上位2割。*は信用買い残を集めていないので、回転率と値動きだけの点数。</p>
<ul>
<li><b>500〜1000億円の人気株は最速日に平均{Mi["abs"]}%で、全銘柄平均を{Mi["ex"]}ポイント上回った。</b>同じ規模の人気でない株は{Mi["rest"]}ポイント。</li>
<li>規模が大きいほど効果は小さい。いちばん強いのは<b>100〜300億円の人気株</b>だが、翌日の下げもいちばん大きい。</li>
<li>信用買い残のデータがない年は、回転率と値動きだけで見ると、2019〜22年は{Mi["old"]}ポイント（上回ったのは4年中{Mi["oldn"]}年）、2013〜18年は{Mi["old2"]}ポイント。いつも効くわけではない。</li></ul>
<h3>500〜1000億円：年ごと</h3>
<div class="dense">{Mi["t2"]}</div>
<p class="sm">（差）は全銘柄平均との差、ポイント。「普段の日と比べた位置」は、2019年7月以降の普段の日を含めて、最速日の上振れが上から何%の大きさか（回転率と値動きの点数で計算）。30%なら10日に3日は起きる幅。</p>
<h3>500〜1000億円：いつ買って、いつ売るか（人気株の平均騰落率%、コストを引く前）</h3>
<div class="dense">{Mi["t3"]}</div>
<ul>
<li><b>先回りの買いと、その後の売り</b>：2025年は5〜2日前に先に上がり、当日の寄り付きで買うと翌日の引けで損になった。小型株と同じ形で、まだ1回だけ。</li>
<li>売値と買値の差は往復で約{Mi["spr"]}%（日足からの推定）。引けの板寄せならかからない。</li>
<li>この規模を狙う投稿がどれだけあるかは調べていない（6の検索は小型株が対象）。</li></ul>

<h2>4-3. 直近1年のIPO</h2>
<p>最速日の前1年以内に上場した銘柄。流動性は、最速日の11営業日前までの1日売買代金（60日の中央値、上場後が短ければある分だけ）で見た。コード付きのIPO一覧が取れる2016年から。</p>
<div class="dense">{Ip["t1"]}</div>
<p class="sm">「銘柄数」〜「3〜7日後」は2023〜25年の3回の平均。数字は全銘柄平均との差（ポイント）。</p>
<ul>
<li><b>IPOというだけの条件は、10年中{Ip["ac"]}年で全銘柄平均を上回った。</b>ただしIPOでないグロース株も{Ip["gc"]}年上回っていて、2023〜25年の平均は{Ip["g"]}ポイント。<b>「IPOだから」ではなく、小さいグロース株だから上がったと見るほうが合う</b>。</li>
<li><b>流動性で絞ると弱くなる。</b>全上場株の上位20%に入るIPOは{Ip["h"]}ポイントで、上回ったのは10年中{Ip["hc"]}年。銘柄数も毎年7〜23と少なく、1銘柄で結果が動く。</li>
<li>逆に、流動性の高い「IPOでない」グロース株は{Ip["gh"]}ポイントで、10年中{Ip["ghc"]}年。集計した後で見つけた条件なので、来年も続くかは割り引いて見る。</li></ul>
<h3>年ごと</h3>
<div class="dense">{Ip["t2"]}</div>
<ul>
<li><b>先回りの買いと、その後の売り</b>：2025年は5〜2日前に先に上がり、当日の寄り付きで買うと、翌日の引けでは全部でも流動性上位でも損だった。</li>
<li>IPOはロックアップ（上場後しばらく大株主が売れない約束）が明ける時期が銘柄ごとに違う。その売りの影響は分けていない。</li>
<li>上場廃止になった銘柄は株価データに無いため、含まれていない。</li></ul>

<h2>5. いつ買って、いつ売るか</h2>
<p>300億円未満・低流動の、個人人気スコア上位2割の平均騰落率（%、相場全体の動きを含む、コストを引く前）。</p>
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

<h2>5-2. 最速日のあと5営業日</h2>
<p>最速日の引けから5営業日後の引けまで（年明けの1週目まで）の騰落率%。全銘柄平均との差ではなく、実際の値動き。2016〜25年の10回の平均。</p>
<div class="dense">{Af["a"]}</div>
<p class="sm">「普段の5日間」は、2019年7月以降のほかの日に同じ条件で5営業日持った場合の平均。人気株は、信用買い残のデータがない2022年以前は回転率と値動きだけで選んだ。大発会は、2019年以降は2日後、2018年以前は3日後にあたる。</p>
<ul>
<li><b>小型株は最速日のあとも上がる年が多い。</b>小型・低流動は10年中{ag("小型・低流動")["up"]}年、直近1年のIPOも{ag("直近1年のIPO")["up"]}年でプラス。</li>
<li><b>ただし平均は2018年に大きく引っ張られている。</b>12月25日の急落からの反発の年で、除くと小型・低流動は{s(ag("小型・低流動")["cum"])}%から{s(ag("小型・低流動")["ex"])}%に縮む。グロース250は{s(ag("G250")["cum"])}%から{s(ag("G250")["ex"])}%になり、ほぼ消える。</li>
<li><b>負ける年は大きい。</b>2021年は小型・低流動の人気株が{s(Af["G"]["小型・低流動の人気株"]["2021"]["cum"])}%、直近1年のIPOが{s(Af["G"]["直近1年のIPO"]["2021"]["cum"])}%。</li>
<li><b>先回りした人の売り</b>：2025年の直近1年のIPOは1日後に{a25("直近1年のIPO", "d1")}%、100〜300億円の人気株は{a25("100〜300億円の人気株", "d1")}%。それでも5日後までの合計は{a25("直近1年のIPO", "cum")}%と{a25("100〜300億円の人気株", "cum")}%だった。</li>
<li>日経平均は10年中{ag("N225")["up"]}年、TOPIXは{ag("TOPIX")["up"]}年でプラス。年明けの相場全体の動き次第で、はっきりした傾向とは言えない。</li></ul>
<h3>年ごと（最速日の引け→5営業日後の引け、%）</h3>
<div class="dense">{Af["b"]}</div>
<h3>指数ごと</h3>
<div class="dense">{Af["i"]}</div>
<details><summary>指数ごとの年別の合計を見る</summary><div class="dense">{Af["j"]}</div></details>
<p class="sm">*は2022年4月に終わった指数。データの出どころは2番と同じ。</p>

<h2>6. 同じことを考える人がいたら</h2>
<p>同じ仕込みと同じ売り方をする人が増えると、上昇は前倒しになり、当日や翌日に下がりやすくなる。</p>
{table(["年", "前5〜2日", "最速日", "翌日", "3〜7日後"], [["2023", "−2.06", "+1.05", "−0.14", "−1.86"], ["2024", "−1.31", "+0.83", "+0.70", "−0.42"], ["2025", "+1.09", "+0.88", "−0.75", "+1.96"]], hl=(2,))}
<p class="sm">個人人気スコア上位2割と、全銘柄平均との差（ポイント）</p>
<ul>
<li>2025年は初めて事前に買われ、翌日に上振れの大半を失った。先回りが増えた形と合うが、まだ1回だけ。</li>
<li><b>Xの投稿</b>（2026-12-24に約40通りの語で検索。さかのぼれたのは11月25日頃まで）：「小型株をNISA最速日狙いで先回りする」投稿は見つからなかった。</li>
<li>「12月29日から来年の枠」という日付は広く知られ、<a href="https://x.com/takafumiaoki001/status/2134936870694027561" target="_blank" rel="noopener">29日からNISAの買いが入る</a>、<a href="https://x.com/kabu_capstrat/status/2129861308132753688" target="_blank" rel="noopener">損出しの後にNISAの買い</a>という投稿はある。</li>
<li>鍵アカウント、Discord、有料サロンは見えないので、先回りがいないとは言えない。</li></ul>

<h2>7. 2026年に条件に当てはまる銘柄</h2>
<p>12月23日の終値時点。<b>買いの推奨ではなく、条件に機械的に当てはまる銘柄の一覧</b>。300億円未満は4の条件（{n}銘柄）、300億円以上は4-2の条件（売買代金の上限なし）。IPOは4-3の条件で、点数は付けず売買代金の多い順。どれも12月末に権利が落ちる銘柄は除いた。</p>
<div class="bt" id="bt"></div>
<p class="sm">項目名を押すと高い順、もう一度押すと低い順。横に動かしても銘柄名は残る。</p>
<div class="scroll tall names" id="names"></div>
<p class="sm"><b>人気順</b>＝個人人気スコアの順位（1がいちばん人気）。<b>1・3・6か月%</b>＝11/23・9/23・6/23以前の最後の終値から。<b>年初来の最大上昇%</b>＝2025年末の終値から、今年いちばん高かった値段（取引時間中の高値）まで。今年上場した銘柄の年初来は、上場初日の終値から。<b>高値から%</b>＝その高値から今の株価まで。株式分割は調整済み。「—」は、その時点でまだ上場していなかったか、データがない銘柄。</p>

<h2>8. この検証の限界</h2>
<ul>
<li>新NISAの枠での最速日は3回しかない。条件どうしの細かい優劣は決められない。</li>
<li>上場廃止になった銘柄が抜けている。時価総額は今の株数で計算した概算。</li>
<li>投資家ごとの売買は週単位でしか分からず、最速日だけを取り出せない。NISAの買いが、ほかの個人の売りに隠れている可能性は残る。</li>
<li>各群の平均は、上下1%の極端な値を丸めて計算した。</li></ul>
</div>
<script>
const tip=document.getElementById('tip');
const LIST={json.dumps(LIST, ensure_ascii=False, separators=(",", ":"))};
const H=['銘柄','人気順','株価','時価総額(億円)','売買代金(億円/日)','信用買い残÷株数%','年率回転率%','値動きSD%','1か月%','3か月%','6か月%','年初来%','年初来の最大上昇%','高値の日','高値から%'];
const nf=(v,d)=>v.toLocaleString('ja-JP',{{minimumFractionDigits:d,maximumFractionDigits:d}}).replace('-','−');
let band=Object.keys(LIST)[0],key=1,dir=1;
function drawList(keep){{
  const box=document.getElementById('names'),sl=box.scrollLeft,get=(r,k)=>k===0?r[1]:r[k+1];
  const rows=LIST[band].slice().sort((a,b)=>{{const x=get(a,key),y=get(b,key);if(x==null||y==null)return (x==null)-(y==null);return (x<y?-1:x>y?1:0)*dir||a[2]-b[2]}});
  const cell=(r,k)=>{{const v=get(r,k);if(v==null)return '—';if(k===13)return v;if(k>=8)return `<span class="${{v>0?'pos':v<0?'neg':''}}">${{v>0?'+':''}}${{nf(v,0)}}</span>`;return nf(v,k===2?(v%1?1:0):k===4?(v<10?2:1):k===5||k===7?1:0)}};
  box.innerHTML='<table><thead><tr>'+H.map((h,k)=>k===1&&band.includes('IPO')?'売買代金順':h).map((h,k)=>`<th tabindex="0" data-k="${{k}}" class="${{k===key?'on':''}}" aria-sort="${{k===key?(dir<0?'descending':'ascending'):'none'}}">${{h}}${{k===key?(dir<0?' ▼':' ▲'):''}}</th>`).join('')+'</tr></thead><tbody>'+rows.map(r=>`<tr><td><span>${{r[0].replace(/&/g,'&amp;').replace(/</g,'&lt;')}}</span><div class="sub"><span>${{r[1]}}</span>${{r[16]?' '+r[16]:''}}</div></td>`+H.slice(1).map((_,i)=>`<td>${{cell(r,i+1)}}</td>`).join('')+'</tr>').join('')+'</tbody></table>';
  box.scrollLeft=sl;if(!keep)box.scrollTop=0;
  document.getElementById('bt').innerHTML=Object.keys(LIST).map(b=>`<button type="button" data-b="${{b}}" aria-pressed="${{b===band}}">${{b}}（${{LIST[b].length}}）</button>`).join('');
}}
const pick=e=>{{const t=e.target.closest('th[data-k]');if(!t||(e.type==='keydown'&&e.key!=='Enter'))return;const k=+t.dataset.k;if(k===key)dir=-dir;else{{key=k;dir=k<2?1:-1}}drawList();if(e.type==='keydown')document.querySelector(`#names th[data-k="${{k}}"]`).focus()}};
['click','keydown'].forEach(v=>document.getElementById('names').addEventListener(v,pick));
document.getElementById('bt').addEventListener('click',e=>{{const b=e.target.closest('button');if(b){{band=b.dataset.b;drawList()}}}});
drawList();
document.querySelectorAll('.hit').forEach(r=>['pointerenter','focus','click'].forEach(e=>r.addEventListener(e,()=>{{tip.textContent=r.dataset.t}})));
</script></body></html>"""
OUT.write_text(page, encoding="utf-8", newline="\n")
print(OUT, len(page), {k: len(v) for k, v in LIST.items()})
