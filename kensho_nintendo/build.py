# -*- coding: utf-8 -*-
"""仮説検証「任天堂ダイレクトの前後で任天堂株は下がるか」(2026-12-22・本人の依頼)

本人の仮説(原文ママ)：「任天堂ダイレクトの1日前には、とか、その日の場中には下がるっていう最近の傾向がある」
定義は2026-12-22に本人が選んだもの(下の DEF)。元の作業フォルダは C:\\Users\\yt\\nintendo-direct-study。
日足は price_7974.json(Yahoo 7974.T・2026-12-22取得)。py kensho_nintendo/build.py で docs/kensho_nintendo.html を作り直す(取得なし)。
"""
import datetime as dt
import html
import json
import statistics as st
from pathlib import Path

from scipy import stats

BASE = Path(__file__).parent
OUT = BASE.parent / "docs" / "kensho_nintendo.html"
START, END = dt.date(2021, 12, 22), dt.date(2026, 12, 22)

# (日本の配信日, 夜=1/朝=0, 名前)。日本語版Wikipediaの一覧と任天堂公式の日本ページ(2025年以降は配信時刻あり)で確認
EV = [('2022-02-10', 0, 'Direct 全般'), ('2022-06-22', 1, 'ゼノブレイド3'), ('2022-06-28', 1, 'mini ソフトメーカー'),
      ('2022-08-10', 1, 'スプラトゥーン3'), ('2022-09-13', 1, 'Direct 全般'),
      ('2023-02-09', 0, 'Direct 全般'), ('2023-06-21', 1, 'Direct 全般'), ('2023-08-31', 1, 'マリオ ワンダー'), ('2023-09-14', 1, 'Direct 全般'),
      ('2024-02-21', 1, 'ソフトメーカー'), ('2024-06-18', 1, 'Direct 全般'), ('2024-08-27', 1, 'ソフトメーカー'),
      ('2025-03-27', 1, 'Direct 全般'), ('2025-04-02', 1, 'Switch 2'), ('2025-04-17', 1, 'マリオカート ワールド'),
      ('2025-06-18', 1, 'ドンキーコング バナンザ'), ('2025-07-31', 1, 'ソフトメーカー'), ('2025-08-19', 1, 'エアライダー'),
      ('2025-09-12', 1, 'Direct 全般'), ('2025-10-23', 1, 'エアライダー2'),
      ('2026-01-29', 1, 'トモダチコレクション'), ('2026-02-05', 1, 'ソフトメーカー'), ('2026-05-07', 0, 'Star Fox'),
      ('2026-06-09', 1, 'Direct 全般'), ('2026-06-30', 1, 'スプラトゥーン レイダース'), ('2026-08-04', 1, 'FE 万紫千紅'),
      ('2026-09-08', 1, 'ゼルダ40周年'), ('2026-09-09', 1, 'Direct 全般'), ('2026-10-31', 1, 'ピクミンの日')]
COLS = [('5日前', -5, 'cc'), ('3日前', -3, 'cc'), ('1日前', -1, 'cc'), ('当日場中', 0, 'oc'),
        ('翌日', 1, 'cc'), ('3日後', 3, 'cc'), ('5日後', 5, 'cc')]


def load():
    d = json.loads((BASE / "price_7974.json").read_text())["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    rows = []
    for i, ts in enumerate(d["timestamp"]):
        day = dt.datetime.fromtimestamp(ts, dt.UTC).astimezone(dt.timezone(dt.timedelta(hours=9))).date()
        if q["open"][i] is not None and q["close"][i] is not None:
            rows.append((day, q["open"][i], q["close"][i]))
    return rows


def main():
    rows = load()
    days = [r[0] for r in rows]
    O = [r[1] for r in rows]
    C = [r[2] for r in rows]
    cc = lambda i: (C[i] / C[i - 1] - 1) * 100
    oc = lambda i: (C[i] / O[i] - 1) * 100
    f = {'cc': cc, 'oc': oc}
    out = []
    for s, night, name in EV:
        j = dt.date.fromisoformat(s)
        i = max(k for k, x in enumerate(days) if (x <= j if night else x < j))
        r = {'s': s, 'night': night, 'name': name, 'd0': days[i]}
        for lab, off, kind in COLS:
            r[lab] = f[kind](i + off) if i + off < len(days) else None
        out.append(r)
    base = [i for i, x in enumerate(days) if START <= x <= END and i > 0]
    B = {'cc': [cc(i) for i in base], 'oc': [oc(i) for i in base]}

    def cell(v):
        if v is None:
            return '<td class="num">-</td>'
        return f'<td class="num {"neg" if v < 0 else "pos"}">{v:+.1f}</td>'

    summ = []
    for lab, off, kind in COLS:
        v = [r[lab] for r in out if r[lab] is not None]
        n, dn = len(v), sum(x < 0 for x in v)
        bd = sum(x < 0 for x in B[kind]) / len(B[kind])
        p = stats.binomtest(dn, n, bd).pvalue
        summ.append((lab, n, dn, bd, p, st.mean(v), st.median(v), st.mean(B[kind]), stats.ttest_1samp(v, st.mean(B[kind])).pvalue))
    t1 = ''.join(
        f'<tr{" class=\"hl\"" if p < 0.05 else ""}><td class="l">{lab}</td><td class="num">{dn}/{n}</td><td class="num">{dn / n * 100:.0f}%</td>'
        f'<td class="num">{bd * 100:.0f}%</td><td class="num">{p:.2f}</td><td class="num {"neg" if m < 0 else "pos"}">{m:+.2f}%</td>'
        f'<td class="num">{md:+.2f}%</td><td class="num">{bm:+.2f}%</td></tr>'
        for lab, n, dn, bd, p, m, md, bm, tp in summ)
    yr = ''
    for y in range(2022, 2027):
        sub = [r for r in out if r['s'].startswith(str(y))]
        yr += f'<tr><td class="l">{y}</td><td class="num">{len(sub)}</td>' + ''.join(
            f'<td class="num">{sum(r[l] < 0 for r in sub if r[l] is not None)}</td>' for l, _, _ in COLS) + '</tr>'
    # 2026年の普段の場中・前日比の下落率
    b26 = [i for i, x in enumerate(days) if x.year == 2026]
    oc26 = sum(oc(i) < 0 for i in b26) / len(b26)
    cc26 = sum(cc(i) < 0 for i in b26) / len(b26)
    p26 = stats.binomtest(8, 9, oc26).pvalue
    ev = ''.join(
        f'<tr><td class="l num">{r["s"][2:].replace("-", "/")}<small>{"夜" if r["night"] else "朝"}</small></td>'
        f'<td class="l">{html.escape(r["name"])}</td><td class="num hide-m">{r["d0"].month}/{r["d0"].day}</td>'
        + ''.join(cell(r[l]) for l, _, _ in COLS) + '</tr>' for r in reversed(out))
    css = (BASE.parent / "docs" / "kensho_ma25bounce.html").read_text(encoding="utf-8").split("<style>")[1].split("</style>")[0]
    css += "\n.hide-m{} @media (max-width:600px){.hide-m{display:none} td small{display:block}}\n"
    page = f"""<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>任天堂ダイレクトの前後で任天堂株は下がるか</title>
<style>{css}</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-22</div>
<h1>任天堂ダイレクトの前後で任天堂株は下がるか</h1>
<p class="sub">本人の仮説（原文ママ）：「任天堂ダイレクトの1日前には、とか、その日の場中には下がるっていう最近の傾向がある」。過去5年のダイレクト29回で、前後の日の任天堂（7974）の値動きを数えた。</p>
<div class="def"><b>ルール（2026-12-22に本人が選んだもの）</b><ul>
<li><b>対象</b>：2021-12-22〜2026-12-22 の、全般のダイレクト・単独タイトルのダイレクト・ソフトメーカーラインナップ（Direct mini 含む）29回。Indie World・Pokémon Presents・映画・ミュージアム・ニンテンドー・ワールドのダイレクトは除く</li>
<li><b>当日</b>：発表前の最後の営業日。夜（22〜23時）の配信はその日、朝7時の配信（3回）は前営業日、土曜の配信（ピクミンの日）は金曜</li>
<li><b>測り方</b>：当日は<b>場中</b>（始値→終値）。前後の日は<b>その日1日の騰落</b>（前日終値→その日の終値）。日数はすべて営業日</li>
<li><b>比較</b>：同じ期間の任天堂の全営業日（{len(base):,}日）。下落＝0%未満。p値は「普段と同じ下落率なら、この回数以上にずれる確率」（二項検定）</li>
</ul></div>
<p class="note">配信時刻は、2025年以降は任天堂公式の日本ページの配信時刻、それより前は日本語版と英語版のWikipediaの日付の差で判定（米国と同じ日付＝日本の16時以降＝大引け後）。日足は Yahoo（分割調整済み）。</p>

<h2>結果</h2>
<div class="key"><ul>
<li><b>はっきり下がったのは翌日だけ</b>：29回中20回下落（69%・普段50%・p=0.04）、平均-1.27%</li>
<li><b>1日前・当日の場中は普段と差がない</b>：1日前の下落15/29（52%）、当日場中14/29（48%）。5日前・3日前・3日後・5日後も差なし</li>
<li><b>2026年だけは当日場中が9回中8回下落</b>：2026年の普段の場中下落率{oc26 * 100:.0f}%と比べるとp={p26:.2f}。ただし結果を見てから2026年を切り出しており、根拠としては弱い。2026年の任天堂は年初から下げ基調（年間の前日比下落率{cc26 * 100:.0f}%）</li>
</ul></div>
<div class="tw"><table><thead><tr><th class="l">測った日</th><th>下落<br>回数</th><th>下落<br>割合</th><th>普段の<br>下落率</th><th>p値</th><th>平均</th><th>中央値</th><th>普段の<br>平均</th></tr></thead><tbody>{t1}</tbody></table></div>
<p class="note">色付きの行は p&lt;0.05。</p>

<h2>年ごとの下落回数</h2>
<div class="tw"><table><thead><tr><th class="l">年</th><th>回数</th>{''.join(f'<th>{l.replace("当日場中", "当日<br>場中")}</th>' for l, _, _ in COLS)}</tr></thead><tbody>{yr}</tbody></table></div>

<h2>各回の騰落（%）</h2>
<p class="note mob">スマホ幅では「当日」（発表前の最後の営業日）の列を省略しています。</p>
<div class="tw"><table><thead><tr><th class="l">配信日</th><th class="l">回</th><th class="hide-m">当日</th>{''.join(f'<th>{l.replace("当日場中", "当日<br>場中").replace("日前", "<br>日前").replace("日後", "<br>日後")}</th>' for l, _, _ in COLS)}</tr></thead><tbody>{ev}</tbody></table></div>

<h2>注意</h2>
<ul class="note">
<li>翌日の下げがダイレクトのせいとは限らない（推測）。2025-04の関税ショック（Switch 2の回の3日後 -7.8%）など相場全体の動きが混ざる。日経平均との差は今回の比較に入れていない</li>
<li>決算も混ざる。2026-02-04（ソフトメーカーの1日前）の -11.0% は決算の反応とみられる（推測・未確認）</li>
<li>2026-09-08 と 09-09 は2日連続の配信で、前後の日が重なる</li>
<li>29回と少ないので、p値0.04でも偶然の可能性は残る（7つの日を同時に見ているので、どれか1つが p&lt;0.05 になる確率はもっと高い）</li>
</ul>
<p class="note">museが毎回、前日（当日の前営業日）に通知する（2026-12-22から・定義は本検証と同じ）。</p>
</div></body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print("wrote", OUT, len(out), "events")


if __name__ == "__main__":
    main()
