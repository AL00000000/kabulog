# -*- coding: utf-8 -*-
"""インテグラル(5842)の検証ページ docs/kensho_integral.html を data.json から作る。
本人の依頼（2026-12-23）：「管理報酬、自己投資、成功報酬の3つ全部のそれぞれの遡るだけ遡った過去の数字の推移をグラフにして、
インテグラルの検証として、すべて株ログにまとめて」。自動更新なし。

  python3 kensho_integral/build_page.py
"""
import json
from pathlib import Path

BASE = Path(__file__).parent
D = json.loads((BASE / "data.json").read_text(encoding="utf-8"))
HEAD = (BASE / "head.html").read_text(encoding="utf-8")
OUT = BASE.parent / "docs" / "kensho_integral.html"

C = D["cum"]
FEE, CI, INV = "var(--s1)", "var(--s2)", "var(--teal)"


def oku(v, d=1):
    return "—" if v is None else f"{v/100:,.{d}f}"


def quarters():
    """累計から四半期の値を出す（2022Q1〜2026Q3）。"""
    seq = [("2022", ["2022Q1", "2022H1", "2022Q3", "2022FY"]), ("2023", ["2023Q1", "2023H1", "2023Q3", "2023FY"]),
           ("2024", ["2024Q1", "2024H1", "2024Q3", "2024FY"]), ("2025", ["2025Q1", "2025H1", "2025Q3", "2025FY"]),
           ("2026", ["2026Q1", "2026H1", "2026Q3"])]
    out = []
    for y, keys in seq:
        prev = None
        for i, k in enumerate(keys):
            cur = C[k]
            q = {f: cur[f] - (prev[f] if prev else 0) for f in ("inv", "fee", "ci", "sup", "rev", "opex", "op")}
            q["label"] = f"{y[2:]}/{i+1}Q"
            out.append(q)
            prev = cur
    return out


Q = quarters()


def bars(labels, series, title, unit="億円", h=260, stacked=False, fmt=lambda v: f"{v:,.0f}", note_idx=None):
    """series: [(name, color, values)]。valuesは同じ単位（億円）。負の値も可。"""
    W, L, R, T, B = 760, 52, 12, 22, 44
    n = len(labels)
    vals = [v for _, _, vs in series for v in vs if v is not None]
    if stacked:
        tops = [sum((vs[i] or 0) for _, _, vs in series) for i in range(n)]
        vmax, vmin = max(tops + [0]), 0
    else:
        vmax, vmin = max(vals + [0]), min(vals + [0])
    span = (vmax - vmin) or 1
    vmax += span * 0.12
    if vmin < 0:
        vmin -= span * 0.08
    y = lambda v: T + (vmax - v) / (vmax - vmin) * (h - T - B)
    step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000]
    tick = next(s for s in step if (vmax - vmin) / s <= 6)
    s = [f'<svg viewBox="0 0 {W} {h}" role="img" aria-label="{title}"><g class="grid ax">']
    t = (int(vmin // tick)) * tick
    while t <= vmax:
        s.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end">{t:,.0f}</text>')
        t += tick
    s.append("</g>")
    s.append(f'<line x1="{L}" x2="{W-R}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="var(--ink-3)" stroke-width="1"/>')
    gw = (W - L - R) / n
    k = 1 if stacked else len(series)
    bw = min(gw * 0.72 / k, 46)
    for i, lab in enumerate(labels):
        x0 = L + gw * i + (gw - bw * k) / 2
        base = 0
        for j, (name, col, vs) in enumerate(series):
            v = vs[i]
            if v is None:
                continue
            if stacked:
                y1, y2 = y(base + v), y(base)
                base += v
                x = x0
            else:
                y1, y2 = (y(v), y(0)) if v >= 0 else (y(0), y(v))
                x = x0 + bw * j
            s.append(f'<rect x="{x:.1f}" y="{y1:.1f}" width="{bw-2:.1f}" height="{max(y2-y1,0.8):.1f}" fill="{col}"><title>{lab} {name}: {fmt(v)}{unit}</title></rect>')
            if not stacked and (len(series) <= 3):
                ty = y1 - 4 if v >= 0 else y2 + 12
                s.append(f'<text x="{x+bw/2-1:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="{10.5 if k>1 else 11}" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{fmt(v)}</text>')
        if stacked:
            s.append(f'<text x="{x0+bw/2-1:.1f}" y="{y(base)-4:.1f}" text-anchor="middle" font-size="11" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{fmt(base)}</text>')
        hl = ' font-weight="700" fill="var(--brass)"' if note_idx and i in note_idx else ""
        s.append(f'<text x="{L+gw*i+gw/2:.1f}" y="{h-B+18}" text-anchor="middle" class="axl"{hl}>{lab}</text>')
    s.append("</svg>")
    keys = "".join(f'<span><i style="background:{c};height:10px;width:12px"></i>{nm}</span>' for nm, c, _ in series)
    return f'<div class="chart">{"".join(s)}</div><div class="keys">{keys}<span>単位：{unit}</span></div>'


def lines(labels, series, title, unit="億円", h=240):
    W, L, R, T, B = 760, 52, 12, 22, 44
    vals = [v for _, _, vs in series for v in vs if v is not None]
    vmax = max(vals) * 1.12
    vmin = 0
    y = lambda v: T + (vmax - v) / (vmax - vmin) * (h - T - B)
    n = len(labels)
    x = lambda i: L + (W - L - R) * (i + 0.5) / n
    tick = next(s for s in [10, 20, 50, 100, 200, 500, 1000] if vmax / s <= 6)
    s = [f'<svg viewBox="0 0 {W} {h}" role="img" aria-label="{title}"><g class="grid ax">']
    t = 0
    while t <= vmax:
        s.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end">{t:,.0f}</text>')
        t += tick
    s.append("</g>")
    for name, col, vs in series:
        pts = [(x(i), y(v)) for i, v in enumerate(vs) if v is not None]
        s.append('<polyline fill="none" stroke="%s" stroke-width="2.2" points="%s"/>' % (col, " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)))
        for i, v in enumerate(vs):
            if v is None:
                continue
            s.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.2" fill="{col}"><title>{labels[i]} {name}: {v:,}{unit}</title></circle>')
            s.append(f'<text x="{x(i):.1f}" y="{y(v)-8:.1f}" text-anchor="middle" font-size="10.5" fill="var(--ink-2)" font-family="IBM Plex Mono,monospace">{v:,}</text>')
    for i, lab in enumerate(labels):
        s.append(f'<text x="{x(i):.1f}" y="{h-B+18}" text-anchor="middle" class="axl">{lab}</text>')
    s.append("</svg>")
    keys = "".join(f'<span><i style="background:{c}"></i>{nm}</span>' for nm, c, _ in series)
    return f'<div class="chart">{"".join(s)}</div><div class="keys">{keys}<span>単位：{unit}</span></div>'


# ---------- 年ごと ----------
YL = ["2021年", "2022年", "2023年", "2024年", "2025年", "2026年1〜9月"]
YK = ["2021FY", "2022FY", "2023FY", "2024FY", "2025FY", "2026Q3"]
yr = {f: [C[k][f] / 100 for k in YK] for f in ("fee", "ci", "inv", "rev", "op", "sup", "opex")}
chart_year = bars(YL, [("管理報酬", FEE, yr["fee"]), ("成功報酬（実現）", CI, yr["ci"]), ("自己投資などの投資収益", INV, yr["inv"])],
                  "年ごとの3つの収益", note_idx={5})

QL = [q["label"] for q in Q]
chart_q_fee = bars(QL, [("管理報酬", FEE, [q["fee"] / 100 for q in Q])], "四半期ごとの管理報酬", h=220, fmt=lambda v: f"{v:.1f}")
chart_q_ci = bars(QL, [("成功報酬（実現）", CI, [q["ci"] / 100 for q in Q])], "四半期ごとの成功報酬", h=220)
chart_q_inv = bars(QL, [("投資収益", INV, [q["inv"] / 100 for q in Q])], "四半期ごとの投資収益", h=230)

K = D["kpi"]
PL = K["periods"]
chart_feaum = bars(PL, [("報酬の対象になる運用資産（Fee-Earning AUM）", FEE, K["fe_aum"])], "Fee-Earning AUM", h=230)
chart_pi = lines(PL, [("自己投資の評価額（FV）", INV, K["pi_fv"]), ("自己投資の取得原価", "var(--ctx)", K["pi_cost"])], "自己投資の評価額と取得原価")
chart_uci = bars(PL, [("2号", "#9aa7bd", K["uci_II"]), ("3号", CI, K["uci_III"]), ("4号", "var(--brass)", K["uci_IV"])],
                 "未実現の成功報酬（税引前・ファンド別）", stacked=True, h=240)

q = {k: C[k] for k in C}
rec = D["recurring"]


def row(cells, cls=None):
    return "<tr>" + "".join(f'<td class="n">{c}</td>' if i else f"<td>{c}</td>" for i, c in enumerate(cells)) + "</tr>"


tbl_year = "".join(row([YL[i], oku(C[k]["fee"]), oku(C[k]["sup"]), oku(C[k]["ci"]), oku(C[k]["inv"]), oku(C[k]["rev"]), oku(C[k]["opex"]), oku(C[k]["op"])])
                   for i, k in enumerate(YK))
tbl_q = "".join(row([x["label"], oku(x["fee"]), oku(x["ci"]), oku(x["inv"]), oku(x["rev"]), oku(x["op"])]) for x in Q)
tbl_kpi = "".join(row([PL[i], K["fe_aum"][i], K["pi_fv"][i], K["pi_cost"][i], f'{K["pi_fv"][i]/K["pi_cost"][i]:.1f}倍',
                       "—" if K["ucat"][i] is None else K["ucat"][i], "—" if K["enw"][i] is None else K["enw"][i]]) for i in range(len(PL)))

F = D["funds"]
chart_funds = bars([f'{f["year"]}年 {f["name"]}' for f in F], [("ファンドの規模（出資約束金額）", "var(--s1)", [f["size"] for f in F])], "ファンドの規模", h=230)
UT = D["uci_total_prospectus"]
J = D["jgaap_single"]
tbl_fund = "".join(f'<tr><td>{f["name"]}</td><td class="n">{f["year"]}年</td><td class="n">{f["size"]:,}</td><td style="white-space:normal;font-size:12.5px">{f["detail"]}</td></tr>' for f in F)
tbl_j = "".join(row([f'{y}年', f'{s/100000:,.1f}', f'{o/100000:,.1f}']) for y, s, o in zip(J["years"], J["sales"], J["ordinary"]))
est = [("2009〜2013年", "1号 112億円", "約2"), ("2014〜2016年", "2号 442億円", "約9"), ("2017〜2020年", "3号 730億円", "約15"), ("2021年（実績30.1）", "4号 1,238億円（6月〜）", "約14＋3号の残り"), ("2025年〜（実績75.5）", "5号 2,500億円", "約50")]
tbl_est = "".join(row(list(e)) for e in est)
sec_history = f"""
<section>
<h2><span class="n">08</span>2020年以前：さかのぼれるのはファンドの規模まで</h2>
<blockquote class="req">本人の依頼（原文ママ）：「インテグラルという会社5842の上場の時の目論見書を持ってきてほしい。それを調べて、この会社の収益の大きく分けた3つの柱について、遡れる限り昔のデータから現在までをすべてグラフにして」</blockquote>
<p class="lead">上場時の有価証券届出書（目論見書の中身とほぼ同じ書類）を EDINET から取って全244ページを調べた。<b>3つの柱に分けた数字は2021年12月期・2022年12月期の2年分と2023年1〜6月しか載っていない</b>。連結の財務諸表をIFRSで作り始めたのが2021年12月期で、それより前は連結の数字そのものが開示されていない。</p>
{chart_funds}
<div class="scroll"><table><thead><tr><th>ファンド</th><th>組成</th><th>規模（億円）</th><th>内訳（届出書の沿革の原文の要約）</th></tr></thead><tbody>{tbl_fund}</tbody></table></div>
<p class="small">1〜4号は届出書「沿革」の最終の出資約束金額、5号は決算短信。会社設立は2006年1月。</p>
<ul>
<li><span class="badge i">AIの推計</span>管理報酬は投資期間中「出資約束金額×約2%」なので、ファンドの規模から<b>各時期の管理報酬のおおよその下限</b>は出せる。投資期間が終わったファンドの「残りの取得原価×1.85〜2%」は開示がないので入れていない。<b>実績ではない</b>。</li>
</ul>
<div class="scroll"><table><thead><tr><th>時期</th><th>投資期間中のファンド</th><th>管理報酬（億円/年、AIの推計）</th></tr></thead><tbody>{tbl_est}</tbody></table></div>
<ul>
<li>成功報酬：届出書の注記では、2021年・2022年とも受け取りはゼロ、全部売ったと仮定した見込み額（税引前・当社グループ分）は<b>2020年末 {UT["2020末"]/100:.0f}億円</b>・2021年末 {UT["2021末"]/100:.0f}億円・2022年末 {UT["2022末"]/100:.0f}億円。<b>2020年以前に成功報酬を受け取ったかは、届出書からは分からない</b>（連結の過去の数字がないため）。</li>
<li>自己投資：2021年末の評価額257億円・取得原価64億円（4.0倍）が届出書で一番古い値。</li>
</ul>
<div class="scroll"><table><thead><tr><th>参考：インテグラル単体（日本基準）</th><th>売上高</th><th>経常利益</th></tr></thead><tbody>{tbl_j}</tbody></table></div>
<p class="small">単位：億円。届出書「提出会社の経営指標等」。単体の売上高は2021年で26.4億円のうち20.5億円が子会社（ファンドの運営会社など）との取引で、<b>管理報酬・成功報酬・自己投資には分けられない</b>ので参考にとどめる。<span class="badge i">AIの見方</span>2018年の26.6億円・経常利益15.7億円は2019年（9.5億円）より大きく、何か大きな入金（ファンドからの分配など）があった可能性があるが、届出書に説明はない。</p>
</section>
"""

IB = D["inv_breakdown"]
fvchg = [(a + b) / 100 for a, b in zip(IB["pf"], IB["sub"])]
chart_fv = bars(IB["years"], [("評価額の変化（ポートフォリオ＋子会社）", INV, fvchg), ("売った利益（実現利益）", "var(--ctx)", [r / 100 for r in IB["realized"]])], "評価額の変化", h=240)
Qa = D["qa_20261223"]
mcap = Qa["price"] * Qa["shares"] / 1e8
mcap_x = Qa["price"] * (Qa["shares"] - Qa["treasury"]) / 1e8
stable = (Qa["fee26"] + Qa["sup26"] - Qa["recurring_cost26"]) / 100
gain = [K["pi_fv"][K["periods"].index(pp)] - K["pi_cost"][K["periods"].index(pp)] for pp in ["2021末", "2022末", "2023末", "2024末", "2025末", "2026/9"]]
gl = ["2021末", "2022末", "2023末", "2024末", "2025末", "2026/9"]
tbl_fv = "".join(row([IB["years"][i], f'{fvchg[i]:+.1f}', f'{IB["pf"][i]/100:+.1f}', f'{IB["sub"][i]/100:+.1f}', f'{IB["realized"][i]/100:.1f}', f'{gain[i]}' + ("" if i == 0 else f'（{gain[i]-gain[i-1]:+d}）')]) for i in range(6))
a24, a25 = C["2024FY"], C["2025FY"]
def dl(f): return f'{(a25[f]-a24[f])/100:+.1f}'
tbl_2425 = "".join(row([nm, oku(a24[f]), oku(a25[f]), dl(f)]) for nm, f in [("成功報酬", "ci"), ("自己投資などの投資収益", "inv"), ("管理報酬", "fee"), ("経営支援料", "sup"), ("収益合計", "rev"), ("営業費用", "opex"), ("営業利益", "op")])
b24, b26 = C["2024Q3"], C["2026Q3"]
tbl_2426 = "".join(row([nm, oku(b24[f]), oku(b26[f]), f'{(b26[f]-b24[f])/100:+.1f}']) for nm, f in [("成功報酬", "ci"), ("自己投資などの投資収益", "inv"), ("管理報酬", "fee"), ("営業費用", "opex"), ("営業利益", "op")])
sec_qa = f"""
<section>
<h2><span class="n">09</span>質問への答え（2026-12-23）</h2>
<blockquote class="req">本人の質問（原文ママ）：「最終利益60億想定で PR 出すと何倍か、あと、今管理報酬だけで75億ぐらいは出るっていう予定だと思うんだけど、これよりも利益が低くなる可能性ってあるのか。また、24年の上振れと26年の下振れの差は何か、24年の上振れと25年の下振れの差は何か、評価額の差について大きく変わった年はあるか。」</blockquote>
<p class="small">「PR」はPER（株価収益率）として答えた（音声入力の誤変換と思われる）。株価は12/23終値{Qa["price"]:,}円、時価総額 約{mcap:,.0f}億円（発行済株式数で計算、自己株式を除くと{mcap_x:,.0f}億円）、12/23の売買代金 約{Qa["turnover_oku"]}億円（{Qa["vol"]:,}株×終値でAIが概算、前日までは1日2億円前後）。</p>

<h3>① 最終利益60億円ならPERは何倍か</h3>
<ul>
<li><b>{mcap:,.0f}億円 ÷ 60億円 ＝ 約{mcap/60:.1f}倍</b>（自己株式を除くと{mcap_x/60:.1f}倍）。</li>
<li>60億円は<b>2025年の実績60.8億円とほぼ同じ</b>で、成功報酬がほとんど入らなかった年の水準。</li>
</ul>

<h3>② 管理報酬だけで75億円 → 利益がそれより低くなることはあるか</h3>
<ul>
<li><b>前提の修正：75億円は管理報酬の「売上」で、利益ではない。</b>2026年の会社見込みは管理報酬{Qa["fee26"]/100:.1f}億円＋経営支援料{Qa["sup26"]/100:.1f}億円に対し、毎年かかる費用が{Qa["recurring_cost26"]/100:.1f}億円。</li>
<li>差し引いた<b>税引前の安定利益は{stable:.1f}億円</b>、<span class="badge i">AIの計算</span>税率約31%（2026年1〜9月の実績）で<b>税引後 約{stable*0.69:.0f}億円</b>。</li>
<li>成功報酬ゼロで自己投資の評価額が下がる年は<b>20億円を下回り、赤字もあり得る</b>。四半期では2022年4〜6月に投資収益−20.6億円、2025年1〜3月に−7.6億円があった。<b>年間でマイナスになった年は2021〜2025年には無い</b>。</li>
<li><span class="badge i">AIの試算</span>自己投資の評価額は{K["pi_fv"][-1]}億円あるので、2割下がると約−90億円で全体が赤字になる規模。</li>
<li>人を増やしているので毎年かかる費用は増えている：2024年{Qa["recurring_cost"]["2024"]/100:.0f}億円 → 2025年{Qa["recurring_cost"]["2025"]/100:.0f}億円 → 2026年見込み{Qa["recurring_cost"]["2026E"]/100:.0f}億円（短信）。</li>
</ul>

<h3>③ 2024年の上振れと2025年の下振れの差</h3>
<div class="scroll"><table><thead><tr><th>項目</th><th>2024年</th><th>2025年</th><th>差</th></tr></thead><tbody>{tbl_2425}</tbody></table></div>
<ul>
<li><b>差のほとんどは成功報酬</b>。2024年は2号ファンドのスカイマーク・イトキン、3号ファンドの豆蔵K2TOP関連・T-Gardenの売却で成功報酬が入った。2025年に売れたのは上場したプリモグローバルの株の一部だけ（短信）。</li>
<li>投資収益の減少は主に、子会社として時価で評価している投資先の値上がりが{IB["sub"][3]/100:.1f}→{IB["sub"][4]/100:.1f}億円に縮んだことと、売った利益が{IB["realized"][3]/100:.1f}→0億円になったこと。</li>
<li>営業費用はむしろ減った。2024年は5号ファンドの投資家集めの手数料と成功報酬に伴う社員の賞与で、一時的な費用が{Qa["onetime"]["2024"]/100:.1f}億円あった（2025年は{Qa["onetime"]["2025"]/100:.1f}億円、短信）。</li>
</ul>

<h3>④ 2024年と2026年の違い（2026年は下振れではない）</h3>
<p class="lead"><b>前提の修正：2026年は下振れしていない。</b>1〜9月で比べると営業利益は2024年{oku(b24["op"])}億円、2026年{oku(b26["op"])}億円で、2026年のほうが上。</p>
<div class="scroll"><table><thead><tr><th>1〜9月の累計</th><th>2024年</th><th>2026年</th><th>差</th></tr></thead><tbody>{tbl_2426}</tbody></table></div>
<ul>
<li>2026年は成功報酬（3号ファンドのM&amp;I・東洋エンジニアリング売却）と管理報酬（5号ファンド）が多く、自己投資の投資収益は少なめ。</li>
<li>2024年は10〜12月だけで成功報酬が{(C["2024FY"]["ci"]-C["2024Q3"]["ci"])/100:.0f}億円入ったので年間で大きく見える。2026年10〜12月にもプリモ株の一部売却とオリバー株の全株売却があった（金額は未公表）。</li>
</ul>

<h3>⑤ 評価額が大きく変わった年</h3>
{chart_fv}
<div class="scroll"><table><thead><tr><th>年</th><th>評価額の変化（合計）</th><th>うちポートフォリオ</th><th>うち子会社</th><th>売った利益</th><th>評価益（前年差）</th></tr></thead><tbody>{tbl_fv}</tbody></table></div>
<ul>
<li><b>大きく増えたのは2023年と2024年</b>。2023年は+{fvchg[2]:.1f}億円のうち約+44億円が上場前の1〜6月（届出書）。2024年は、上場している投資先は株価下落で減った一方、上場していない投資先が業績の改善と「投資から1年たって評価方法を取得価格から変えた」ことで大きく増えた（短信）。</li>
<li>2026年は自己投資の評価益がほぼ横ばい（{gain[4]}→{gain[5]}億円）。短信は、上場していない投資先について、金利の上昇などで評価が下がる要因と、業績の改善で上がる要因の両方を書いている。</li>
<li class="small">評価益の欄はKPI表の自己投資の評価額と取得原価の差（億円）。評価額の変化はファンドを通した持ち分も含むので、評価益の増減とは一致しない。</li>
</ul>
</section>
"""

body = f"""
<body><div class="wrap">
<header class="top">
<div class="eyebrow">CASE STUDY · 5842 インテグラル · 2008–2026</div>
<h1>インテグラルの検証</h1>
<p class="sub">日本の独立系PE（プライベート・エクイティ）ファンド運用会社インテグラル・グループ（5842、東証グロース）の稼ぎ方を、<b>管理報酬・成功報酬・自己投資</b>の3つに分けて、取れる限り過去までさかのぼって並べた。2026-12-23にマイケル・バーリ氏が投資したと伝わったのをきっかけに、チャットで調べた内容をまとめた。数字は<b>上場時の有価証券届出書（目論見書の元になる書類、EDINET）</b>・四半期報告書・決算短信・決算説明資料（IFRS・連結）から拾った。<b>3つに分けた数字は2021年から、四半期は2022年1〜3月から</b>さかのぼれた。それより前はファンドの規模と単体の売上高だけ（下の08）。</p>
<div class="cards">
 <div class="card" style="--c:{FEE}"><div class="lbl">管理報酬（2025年）<br>毎年ほぼ決まって入る</div><div class="big">{oku(C["2025FY"]["fee"])}<span style="font-size:16px">億円</span></div><div class="foot">2026年の会社見込み {oku(D["fee_2026_estimate"])}億円（+0.4%）</div></div>
 <div class="card" style="--c:{CI}"><div class="lbl">成功報酬（実現）<br>2024年 → 2025年 → 2026年1〜9月</div><div class="big">{oku(C["2024FY"]["ci"],0)}→{oku(C["2025FY"]["ci"],0)}→{oku(C["2026Q3"]["ci"],0)}<span style="font-size:16px">億円</span></div><div class="foot">投資先を売った年だけ大きく入る</div></div>
 <div class="card" style="--c:{INV}"><div class="lbl">自己投資の評価額（2026年9月末）<br>取得原価 {K["pi_cost"][-1]}億円</div><div class="big">{K["pi_fv"][-1]}<span style="font-size:16px">億円</span></div><div class="foot">取得原価の{K["pi_fv"][-1]/K["pi_cost"][-1]:.1f}倍・評価は会社の見積もり</div></div>
 <div class="card" style="--c:var(--brass)"><div class="lbl">会社が出す「実質純資産」（2026年9月末）<br>純資産722億円＋未実現成功報酬（税引後）159億円</div><div class="big">881<span style="font-size:16px">億円</span></div><div class="foot">時価総額 約907億円（12/23終値2,594円）→ ほぼ1.0倍</div></div>
</div>
</header>

<section>
<h2><span class="n">00</span>3つの稼ぎ方</h2>
<div class="rule"><ul>
<li><strong style="color:{FEE}">管理報酬</strong>：ファンドの投資家から毎年もらう手数料。<b>投資期間中（約5年）は「出資約束金額×2.0%」</b>、投資期間が終わると<b>「まだ売っていない投資先の取得原価×1.85〜2.0%」</b>（会社資料の原文の要約）。市場が荒れても変わらない。</li>
<li><strong style="color:{CI}">成功報酬（キャリードインタレスト）</strong>：ファンドが投資家に年8%（ハードルレート）を超えて分配したとき、ファンド利益の20%を受け取る。<b>受け取る権利が確定し、後で大きく返す可能性が低くなった時点で</b>収益に計上する（＝実際に投資先を売って分配した時）。</li>
<li><strong style="color:{INV}">自己投資（プリンシパル投資）</strong>：ファンドと並んで自社のお金でも投資している。<b>評価額（公正価値）の変化をそのまま損益計算書に載せる</b>（下の05）。</li>
<li>ほかに投資先からの「経営支援料」（年2〜4億円）がある。下のグラフでは管理報酬に含めず、表に別に載せた。</li>
</ul></div>
</section>

<section>
<h2><span class="n">01</span>年ごとの推移</h2>
<p class="lead">3つの収益を年ごとに並べた（2026年は1〜9月の累計）。<b>管理報酬は2025年に一段上がって横ばい、成功報酬は年によって0〜170億円と振れる、自己投資は毎年プラスだが大きさは振れる</b>。</p>
{chart_year}
<div class="scroll"><table><thead><tr><th>期間</th><th>管理報酬</th><th>経営支援料</th><th>成功報酬</th><th>投資収益</th><th>収益合計</th><th>営業費用</th><th>営業利益</th></tr></thead><tbody>{tbl_year}</tbody></table></div>
<p class="small">単位：億円。「投資収益」は損益計算書の「投資収益総額」（投資売却の実現利益＋ポートフォリオと公正価値評価の子会社の評価額の変化＋配当・利息）。会社はこれを「第三の柱＝プリンシパル投資」の稼ぎとして説明している。2021〜2022年は上場時の有価証券届出書（2023年8月17日提出）、2023年は届出書・2023年Q3四半期報告書・短信から。<b>2020年以前の連結の内訳は開示がない</b>（連結決算をIFRSで作り始めたのが2021年12月期で、上場時の届出書に載る連結は2年分だけ）。</p>
</section>

<section>
<h2><span class="n">02</span>管理報酬：安定しているが、毎年は増えない（階段状）</h2>
{chart_q_fee}
{chart_feaum}
<ul>
<li>2021年に前年より増えたのは<b>4号ファンド（1,238億円）の管理報酬が2021年6月から発生したため</b>（届出書の原文）。2021〜2024年は年30〜38億円で横ばい〜微減（3号・4号の投資期間が進み、売った分だけ計算の元が減る）。</li>
<li><strong>2025年に2倍になったのは5号ファンド（2,500億円）の投資期間が2025年1月に始まったから</strong>（短信の原文）。その後は四半期あたり18〜20億円で横ばい。2026年の会社見込みは75.8億円（+0.4%）。</li>
<li>短信（2026年Q3）の原文：5号の管理報酬は9か月間寄与して増えた一方、<b>3号・4号は投資先の売却で計算の元になる投資残高が減り、全体としてPEは前年同期比で僅かに減少</b>。不動産1号は新しい投資家が加わって増えた。</li>
<li><span class="badge i">AIの見方</span><b>5号だけで 2,500億円×2.0%≒年50億円</b>（GP出資の2%分は対象外なので約49億円）。投資期間（約5年）は2029〜2030年ごろまでと計算できるので、<b>管理報酬（売上）が年50億円以上ある状態はそれまでほぼ固い</b>。その後は「取得原価×1.85〜2%」に切り替わって減るので、6号ファンドを5号より大きく集められるかが次の段。会社資料の図は「4年ごとに次のファンド、規模1.5倍ずつ」という仮定のイメージで、計画ではない。</li>
</ul>
<div class="scroll"><table><thead><tr><th>安定収益だけの損益（会社開示）</th><th>2024年</th><th>2025年</th><th>2026年見込み</th></tr></thead><tbody>
{row(["管理報酬＋経営支援料", oku(rec["2024"]["rev"]), oku(rec["2025"]["rev"]), oku(rec["2026E"]["rev"])])}
{row(["毎年かかる費用（一時費用を除く）", oku(rec["2024"]["cost"]), oku(rec["2025"]["cost"]), oku(rec["2026E"]["cost"])])}
{row(["税引前の安定利益", oku(rec["2024"]["rev"]-rec["2024"]["cost"]), oku(rec["2025"]["rev"]-rec["2025"]["cost"]), oku(rec["2026E"]["rev"]-rec["2026E"]["cost"])])}
{row(["利益率", f'{(rec["2024"]["rev"]-rec["2024"]["cost"])/rec["2024"]["rev"]*100:.0f}%', f'{(rec["2025"]["rev"]-rec["2025"]["cost"])/rec["2025"]["rev"]*100:.0f}%', f'{(rec["2026E"]["rev"]-rec["2026E"]["cost"])/rec["2026E"]["rev"]*100:.0f}%'])}
</tbody></table></div>
<ul class="small">
<li>単位：億円。会社資料の利益率も2024年11%・2025年46%・2026年見込み37%で一致。2024年は5号ファンドの立ち上げ前で管理報酬が少なかった。</li>
<li><b>「粗利率」は出せない</b>：短信の費用は「営業費用（人件費・支払手数料・減価償却費など）」の一本で、売上原価の行がない。会計上の粗利率はほぼ100%になって意味がないので、上の「安定利益の利益率」を代わりに見る。</li>
<li><span class="badge i">AIの見方</span>上の費用には成功報酬・自己投資のための人件費も全部入っているので、管理報酬だけの利益率は実際にはもう少し高いはず。ただし分け方の開示はない。人を増やしている2026年は37%に下がる見込み。<b>安定利益は税引前で約29億円・税引後で約20億円（実効税率30%強と仮定）</b>で、時価総額907億円に対してPER約45倍。株価には成功報酬と自己投資への期待がかなり入っている。</li>
</ul>
</section>

<section>
<h2><span class="n">03</span>成功報酬：毎年安定しては増えない</h2>
{chart_q_ci}
<ul>
<li><b>2021〜2023年9月までは成功報酬が一度も入っていない</b>（届出書・四半期報告書）。初めて入ったのは上場後の2023年10〜12月の33億円。届出書の注記では、全部売ったと仮定した見込み額（税引前・当社グループ分）は2020年末117億円→2021年末153億円→2022年末139億円と、受け取る前から積み上がっていた。</li>
<li>2024年の168億円は、<b>2号ファンドのスカイマーク・イトキン株の売却</b>と、<b>3号ファンドの豆蔵K2TOPホールディングス関連・T-Garden株の売却</b>による分配で実現したもの、2026年1〜3月の89億円は<b>3号ファンドが保有していたM&amp;I（旧豆蔵K2TOPホールディングス）と東洋エンジニアリングの売却</b>による（短信の原文）。売却がない四半期はほぼ0。</li>
</ul>
{chart_uci}
<ul>
<li>「未実現の成功報酬」は、その時点の評価額で全部売ったと仮定したときに受け取れる見込み額（会社の定義）。<b>2026年は3号の分が165→39億円に減ったが、これは実際に受け取って「実現」に移ったため</b>。4号の分は150→186億円と積み上がっている。</li>
<li><span class="badge i">AIの見方</span>成功報酬は<b>投資先を売れた年だけ大きく入る</b>。ROEも2024年37%・2025年10%・直近12か月20%と振れており、主な原因はこれと自己投資の評価額。会社も「合理的な業績予想が困難」として業績予想を出していない（短信の原文）。長い目で増えるかは、ファンドの規模（＝将来の成功報酬の元）が大きくなるかどうか。</li>
</ul>
</section>

<section>
<h2><span class="n">04</span>自己投資：評価額の変化がそのまま損益に載る</h2>
{chart_q_inv}
{chart_pi}
<ul>
<li>2025年1〜3月はマイナス7.6億円（上場している投資先の株価下落）。四半期ごとには振れるが、<b>年単位では2023〜2025年とも黒字</b>。</li>
<li>2022年は1〜3月に+18.5億円、4〜6月に−20.6億円と半年で振れ、年では+14.2億円。2023年1〜6月は+44.2億円（上場前の半年で、ほぼこれが2023年の利益を作った）。</li>
<li>自己投資の評価額は2021年末257億円→2026年9月末446億円。取得原価は70〜112億円で、<b>評価額は取得原価の3.7〜5.4倍</b>。2025年以降は5号ファンドへの出資で取得原価が増えている。</li>
<li>会社資料（英）p30：自己投資の評価額 446億円、取得原価 112億円、<b>4.0倍</b>。上場株・非上場株の内訳はグラフで、数字は読み取れなかった。</li>
</ul>
<div class="scroll"><table><thead><tr><th>時点</th><th>報酬対象の運用資産</th><th>自己投資の評価額</th><th>自己投資の取得原価</th><th>評価額÷原価</th><th>未実現成功報酬（税引後）</th><th>実質純資産</th></tr></thead><tbody>{tbl_kpi}</tbody></table></div>
<p class="small">単位：億円。2022年末・2023年末の運用資産は旧定義（FY2024短信）、2023年末以降は最新短信の値（2023年末の報酬対象運用資産は新定義1,797・旧定義1,835）。実質純資産＝親会社の所有者に帰属する持分＋未実現成功報酬（税引後）で、会社の名前は「経済収益ベース純資産」。</p>
</section>

<section>
<h2><span class="n">05</span>会計：なぜ評価額の変化が損益に載るのか</h2>
<blockquote class="req">本人の質問（原文ママ）：「自己投資っていうところは、評価額の変化をそのまま前回の決算と今回の決算で比較して差分を PL に載せてるっていう理解でいいんだっけ？ iPaaS だからそういう感じになるんだっけ？」</blockquote>
<ul>
<li><strong>ほぼその理解で合っている。</strong>「iPaaS」は<b>IFRS（国際会計基準）</b>のこと。インテグラルは2021年12月期からIFRSを使っており、理由を短信で「投資先企業の公正価値を適切に当社の連結財務諸表に反映するため」と書いている（原文）。</li>
<li>IFRSでは、投資先は<b>「純損益を通じて公正価値で測定」</b>する。期末ごとに評価額を出し直し、<b>前の期末からの増減を「ポートフォリオへの投資の公正価値変動」として損益計算書に載せる</b>。まだ売っていなくても利益（損失）になる。</li>
<li>インテグラルは「投資企業」の扱いなので、株式の過半を持って子会社になった投資先（例：イトキン）も連結せず、評価額で載せる（短信の原文：「投資先企業であるため、連結の対象とはせず、純損益を通じ公正価値で評価」）。ファンドを通して持つ分も「公正価値で評価している子会社の公正価値変動」として損益に入る。</li>
<li>補足：<b>評価額の差分だけではない</b>。売ったときの「実現利益」と配当・利息も同じ「投資収益総額」に入る。売ると、前の期末の評価額との差だけが「実現利益」になる（それまでの値上がりは前の期までに損益に載っている）。</li>
<li>評価の仕方（短信の原文の要約）：上場している投資先は株価、非上場は投資から1年は取得価格、その後は上場している似た会社の指標などを使った評価に切り替える。金利が上がると非上場の評価は下がる方向。<b>非上場の評価額は会社の見積もりで、外から検証できない</b>。</li>
<li><span class="badge i">AIの補足</span>日本の会計基準なら、非上場株は原則取得原価で持ち（大きく値下がりしたら減損）、上場株は時価で持っても値上がり分は純資産に直接入れるのが普通で、<b>値上がりは売るまで損益に出ない</b>。IFRSのインテグラルは、<b>利益が先に出る代わりに、株価が下がると利益も減る</b>。</li>
<li>一方、<b>成功報酬は評価額では計上しない</b>。権利が確定した時点（実際の売却・分配）でしか収益にしないので、評価額ベースの見込みは「未実現の成功報酬」として注記にだけ出ている。</li>
</ul>
</section>

<section>
<h2><span class="n">06</span>ROE</h2>
<div class="scroll"><table><thead><tr><th>期間</th><th>最終利益</th><th>自己資本（期首→期末）</th><th>ROE（平均自己資本）</th></tr></thead><tbody>
{row(["2024年", "181.1", "399 → 576", "37.2%（株探の値）"])}
{row(["2025年", "60.8", "576 → 624", "10.1%"])}
{row(["直近12か月（2025/10〜2026/9）", "134.9", "624 → 722", "約20.0%"])}
</tbody></table></div>
<ul class="small">
<li>単位：億円。直近12か月の利益＝2025年10〜12月24.3億円＋2026年1〜9月110.6億円。本来は2025年9月末の自己資本で平均を取るべきだが、手元に無いので2025年12月末で代わりにした（正しく計算すると少し高くなるはず）。2026年1〜9月の利益をそのまま1年に直すと21.9%だが、1〜3月期の成功報酬が飛び抜けて大きいので高すぎる。</li>
</ul>
</section>

<section>
<h2><span class="n">07</span>企業価値はつけられるか</h2>
<blockquote class="req">本人の質問（原文ママ）：「投資先の会社の情報ってほとんど開示されていないから、バリエーションのつけようがない認識だと、なんだけど合ってる？」</blockquote>
<ul>
<li><span class="badge i">AIの答え</span><b>「つけようがない」は言い過ぎ、「中身を外から検証できない」は合っている。</b>海外の上場PE運用会社（KKR・Blackstoneなど）も投資先の詳細は出していないが、管理報酬・自己投資・成功報酬の3つに分けて評価するのが一般的。</li>
<li>インテグラルは3つとも数字を出している：報酬対象の運用資産3,592億円（→管理報酬は残高×料率で概算できる）、自己投資の評価額446億円、未実現の成功報酬（税引後）159億円。会社自身の「実質純資産」は881億円で、<b>時価総額907億円はその約1.0倍</b>（2026年9月末・12/23終値）。</li>
<li>弱いところ：自己投資と成功報酬の元になる<b>非上場の評価額は会社の見積もり</b>。成功報酬は売却のタイミング次第。なので「会社の評価額を前提にすれば計算は簡単、その評価額が正しいかは過去の実績を信じるかどうか」。参考に、終了・回収中のファンドの平均は投資倍率3.1倍・年率29.8%（会社開示、手数料・報酬を引く前）。</li>
</ul>
</section>

{sec_history}
{sec_qa}
<section>
<h2><span class="n">10</span>データと注意</h2>
<ul class="small">
<li>出典：<b>有価証券届出書（2023年8月17日、EDINET S100RQ45）</b>、四半期報告書 2023年Q3（S100S973）、決算短信 2024年12月期・2025年12月期・2025年Q1〜Q3・2026年Q1〜Q3、2026年Q3決算説明資料（英）、事業計画及び成長可能性に関する事項（2025年3月・2026年3月）。四半期の値は累計の差で出した。</li>
<li>報酬対象の運用資産・自己投資の評価額などは、決算短信の「実績数値ご参考」の表の値（億円）。</li>
<li>2020年以前の3つの内訳は開示がない（上の08）。2026年は9月までで、10〜12月に3号ファンドのプリモグローバルHD株の一部売却と4号ファンドのオリバー株の全株売却があった（短信の後発の記載）ので、成功報酬はさらに増える可能性がある（金額は未開示）。</li>
<li>スクリプト：kensho_integral/build_page.py（data.json から作る）、extract.py（短信のテキストから数字を拾う補助）。自動更新なし（2026-12-23掲載）。</li>
</ul>
</section>
</div>
<style>.chart .axl{{fill:var(--ink-2);font-size:11.5px}}</style>
</body></html>
"""

OUT.write_text(HEAD + body, encoding="utf-8")
print("wrote", OUT)
