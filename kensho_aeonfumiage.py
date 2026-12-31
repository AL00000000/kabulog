# -*- coding: utf-8 -*-
"""イオン型踏み上げトレンド検証（2026-12-30〜31）のページ docs/kensho_aeonfumiage.html を作る。

入力：
  docs/data_jukyu/raw/<code>_<YYYY-MM>.json   松井証券アプリ「売買分析」の日次（千株）
  docs/data_kensho_aeonfumiage/px.json         株探の日足終値（分割調整済み）
  docs/data_kensho_aeonfumiage/kioxia_fresh.json  キオクシア5〜6月の読み直し値（分割後の単位）
自動更新なし。  python kensho_aeonfumiage.py
"""
import glob, json
from pathlib import Path

BASE = Path(__file__).parent
RAW = BASE / "docs" / "data_jukyu" / "raw"
DD = BASE / "docs" / "data_kensho_aeonfumiage"
OUT = BASE / "docs" / "kensho_aeonfumiage.html"
K = ['gb', 'kb', 'hb', 'gs', 'ks', 'hs', 'ur']

# 発行済株式数（株探・2026-12-30時点）、時価総額と20日平均売買代金（株探・2026-12-30取得、売買代金は終値×出来高の概算）
INFO = {
    '2914': ('JT', 2000000000, '12兆3,380億円', '約292億円'),
    '8267': ('イオン', 2783529021, '3兆2,957億円', '約112億円'),
    '4661': ('オリエンタルランド', 1784744000, '6兆2,430億円', '約152億円'),
    '6098': ('リクルート', 1472504149, '24兆5,172億円', '約519億円'),
    '285A': ('キオクシア', 1647171522, '14兆9,580億円', '約1兆2,681億円'),
    '4588': ('オンコリス', 29705400, '1,208億円', '約190億円'),
    '6532': ('ベイカレント', 150227210, '2兆4,119億円', '約280億円'),
}
W = [
    ('2914', '2026-11-06', '2026-12-08', 'JT 騒動後', 'ロシア子会社の一時管理（11/5・11/6の大統領令）の後。11/6・11/9はストップ安で出来高がごく少ない'),
    ('2914', '2026-12-09', '2026-12-30', 'JT その後', '騒動後の1ヶ月の続き（16営業日）'),
    ('8267', '2025-10-10', '2025-11-11', 'イオン', '上昇トレンド中で21営業日の上昇率が最大の区間'),
    ('4661', '2026-10-06', '2026-11-05', 'オリエンタルランド', '同上'),
    ('6098', '2026-07-31', '2026-08-31', 'リクルート', '同上'),
    ('285A', '2026-05-01', '2026-06-03', 'キオクシア', '同上。5/7・5/18は出来高がごく少ない（ストップ高とみられる）'),
    ('4588', '2026-08-21', '2026-09-18', 'オンコリス', '同上。返済売が多く、信用で回っている銘柄'),
    ('6532', '2026-10-01', '2026-10-30', 'ベイカレント', '同上'),
]
# 日証金（日本証券金融）の JT 残高（株探 ashi=shin・2026-12-30取得）。貸株残＝制度信用の売り方、融資残＝買い方
NISSHOKIN = [('11/17', 635400, 2278900), ('11/20', 453700, 2547000), ('12/8', 435800, 2267500),
             ('12/25', 430100, 1929100), ('12/28', 903800, 1969800), ('12/29', 462100, 1947200)]


def rows(code):
    out = {}
    for f in glob.glob(str(RAW / f"{code}_*.json")):
        for r in json.load(open(f, encoding='utf-8'))['rows']:
            out[r['date']] = r
    if code == '285A':
        for d, v in json.load(open(DD / 'kioxia_fresh.json', encoding='utf-8'))['rows'].items():
            out[d] = v
    return out


px = json.load(open(DD / 'px.json'))


def close_before(code, d):
    return [x for x in px[code] if x[0] < d][-1][1]


def close_on(code, d):
    return [x for x in px[code] if x[0] <= d][-1][1]


res = []
for code, a, b, lab, memo in W:
    R = rows(code)
    ds = sorted(d for d in R if a <= d <= b)
    S = {k: sum(R[d][k] for d in ds) for k in K}
    vol = S['gb'] + S['kb'] + S['hb']
    gn = S['gb'] - S['gs']; kn = S['kb'] - S['hs']
    sh = INFO[code][1] / 1000
    h = len(ds) // 2
    g1 = sum(R[d]['gb'] - R[d]['gs'] for d in ds[:h]); g2 = sum(R[d]['gb'] - R[d]['gs'] for d in ds[h:])
    p0 = close_before(code, a)
    cum, series = 0, []
    for d in ds:
        cum += R[d]['gb'] - R[d]['gs']
        series.append((d, cum / sh * 100, close_on(code, d) / p0 * 100 - 100))
    res.append(dict(code=code, a=a, b=b, lab=lab, memo=memo, n=len(ds), ret=close_on(code, b) / p0 - 1,
                    gn=gn, gnv=gn / vol, gns=gn / sh, urv=S['ur'] / vol, kns=kn / sh, g1=g1, g2=g2, series=series))


def pct(x, d=1, sign=False):
    return (f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%")


def man(x):  # 千株 → 万株
    return f"{x/10:,.0f}"


def spark(r):
    s = r['series']; Wd, Ht, P = 220, 90, 6
    ys = [v for _, a, b in s for v in (a, b)] + [0]
    lo, hi = min(ys), max(ys)
    if hi - lo < 1e-9: hi = lo + 1
    sx = lambda i: P + i * (Wd - 2 * P) / max(1, len(s) - 1)
    sy = lambda v: Ht - P - (v - lo) * (Ht - 2 * P) / (hi - lo)
    net = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, (_, v, _) in enumerate(s))
    pr = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, (_, _, v) in enumerate(s))
    return (f'<svg viewBox="0 0 {Wd} {Ht}" class="sp" role="img" aria-label="{r["lab"]}の推移">'
            f'<line x1="{P}" x2="{Wd-P}" y1="{sy(0):.1f}" y2="{sy(0):.1f}" class="z"/>'
            f'<polyline points="{pr}" class="pr"/><polyline points="{net}" class="nt"/></svg>'
            f'<div class="spl"><span class="kpr">株価 {pct(r["ret"],0,True)}</span>　<span class="knt">現物ネット累計 {r["gns"]*100:.2f}%</span></div>')


trs = []
for r in res:
    nm, _, mc, tv = INFO[r['code']]
    hl = ' class="hl"' if r['code'] == '2914' else ''
    trs.append(
        f'<tr{hl}><td class="l" title="{r["memo"]}"><b>{r["lab"]}</b> <small>{r["code"]}</small><small class="mc">時価総額 {mc}・20日平均売買代金 {tv}</small></td>'
        f'<td class="l num">{r["a"][2:].replace("-","/")}〜{r["b"][5:].replace("-","/")}<small>{r["n"]}日</small></td>'
        f'<td class="num {"pos" if r["ret"]>0 else "neg"}">{pct(r["ret"],0,True)}</td>'
        f'<td class="num">{man(r["gn"])}</td>'
        f'<td class="num"><b>{pct(r["gnv"])}</b></td>'
        f'<td class="num">{pct(r["urv"])}</td>'
        f'<td class="num hide-m">{pct(r["gns"],2)}</td>'
        f'<td class="num hide-m">{man(r["g1"])}→{man(r["g2"])}</td>'
        f'<td class="num hide-m">{pct(r["kns"],2,True)}</td></tr>')

cards = "".join(f'<div class="card"><div class="ct">{r["lab"]} <small>{r["a"][2:]}〜{r["b"][5:]}</small></div>{spark(r)}</div>' for r in res)
nrows = "".join(f'<tr><td class="l num">{d}</td><td class="num">{a/1e4:,.1f}</td><td class="num">{b/1e4:,.1f}</td><td class="num">{a/2e9*100:.3f}%</td><td class="num">{b/2e9*100:.3f}%</td></tr>' for d, a, b in NISSHOKIN)

html = f'''<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>イオン型踏み上げトレンド検証 — JTは同じ形か</title>
<style>
:root{{--bg:#F6F6F2;--surface:#fff;--surface-2:#EFEFE9;--line:#DBDBD2;--line-soft:#E8E8E1;--ink:#1B2026;--ink-2:#4E5560;--ink-3:#7C838D;--brass:#9C6B18;--pos:#2C6E4E;--neg:#A8443A;--hl:#F2EDE0;--c1:#3F6FB5;--c2:#B5853F}}
:root[data-theme="dark"]{{--bg:#12161A;--surface:#191E24;--surface-2:#20262D;--line:#2E353D;--line-soft:#252C33;--ink:#E9E7E1;--ink-2:#A8AEB6;--ink-3:#79808A;--brass:#DCA946;--pos:#5FB489;--neg:#D97B6D;--hl:#242019;--c1:#7FA8E8;--c2:#DCA946}}
*{{box-sizing:border-box}}
body{{background:var(--bg);color:var(--ink);font-family:"Zen Kaku Gothic New","Hiragino Kaku Gothic ProN","Yu Gothic",system-ui,sans-serif;font-size:15px;line-height:1.8;margin:0}}
.wrap{{max-width:1000px;margin:0 auto;padding:0 18px 80px}}
h1{{font-size:clamp(22px,4vw,32px);margin:32px 0 6px}} h2{{font-size:19px;margin:34px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
.eyebrow{{font-size:11.5px;letter-spacing:.18em;color:var(--brass);font-weight:700}}
.sub{{color:var(--ink-2);font-size:14px}}
.def{{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--brass);padding:10px 16px;font-size:13.5px;margin:12px 0}}
.def li,.key li{{margin:3px 0}}
.key{{background:var(--surface);border:1px solid var(--line);padding:12px 16px;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:13px;background:var(--surface)}}
th,td{{border-bottom:1px solid var(--line-soft);padding:4px 6px;text-align:right;vertical-align:top}}
th{{background:var(--surface-2);font-weight:700;font-size:12px;line-height:1.3;cursor:help}}
td.l,th.l{{text-align:left}} td[title]{{cursor:help}}
td small{{color:var(--ink-3);font-size:11px;display:block;line-height:1.35}}
.num{{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}}
.pos{{color:var(--pos)}} .neg{{color:var(--neg)}}
tr.hl td{{background:var(--hl)}}
.note{{color:var(--ink-3);font-size:12.5px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}}
.card{{background:var(--surface);border:1px solid var(--line);padding:6px 8px}}
.ct{{font-size:13px;font-weight:700}} .ct small{{color:var(--ink-3);font-weight:400}}
.sp{{width:100%;height:90px}} .sp .z{{stroke:var(--line);stroke-dasharray:3 3}}
.sp polyline{{fill:none;stroke-width:2}} .sp .pr{{stroke:var(--c2)}} .sp .nt{{stroke:var(--c1)}}
.spl{{font-size:11.5px}} .kpr{{color:var(--c2)}} .knt{{color:var(--c1)}}
.raw{{border-left:3px solid var(--ink-3);padding:4px 12px;color:var(--ink-2);font-size:13.5px;margin:8px 0}}
a{{color:var(--ink)}}
@media (max-width:600px){{.wrap{{padding:0 8px 60px}} table{{font-size:11.5px}} th,td{{padding:3px 3px}} th{{font-size:10.5px}} .hide-m{{display:none}} td small.mc{{font-size:9.5px}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-31</div>
<h1>イオン型踏み上げトレンド検証 — JTは同じ形か</h1>
<p class="sub">ロシア子会社の騒動の後のJT（日本たばこ産業）は、思ったほど下がっていない。イオンやオリエンタルランドの上昇トレンドのように、個人の買い支えと機関の売り（空売り）がぶつかり、踏み上げ（空売りの買い戻し）で上がる形になっているのかを、松井証券アプリの売買内訳の約1ヶ月の累計で比べた。</p>
<div class="raw"><b>本人の依頼（原文ママ・抜粋）</b>：「素人が買い支えている状況で、機関の売りと、イオンとかオリエンタルランドの時みたいな踏み上げで上昇トレンド作るみたいな形」「現物買い越しについて通算で1ヶ月ずつぐらいで比較をしてほしい」</div>

<h2>結論（ここからAIの集計と解釈）</h2>
<div class="key"><ul>
<li><b>この比較は実質「空売りの多さ」の比較になる</b>：松井アプリの数字では、どの銘柄も期間累計の<b>現物買い越しが空売りとほぼ同じ量</b>（差は出来高の1%以内）。アプリの内訳は市場全体の出来高を区分ごとに振り分けた推計で、「買の合計＝売の合計」になるように作られているため、信用の新規買と返済売がほぼ釣り合うと、現物買い越し≒空売りになる。<b>個人の現物買いが多いかどうかは、この数字からは分からない</b>。</li>
<li><b>JTの空売りの割合は約24%で、イオン（33%）・オリエンタルランド（45%）より低い</b>。リクルート（25%）・キオクシア（24%）と同じ水準。「イオン・オリエンタルランド並みに売られている」という形は、このデータからは見えない。</li>
<li><b>JTは現物買い越しのペースが後半に落ちている</b>：騒動後の1ヶ月の前半4,815万株→後半2,122万株、その後の16日はさらに細い。上昇トレンドだったオリエンタルランド・ベイカレント・キオクシア・オンコリスは後半に増えていた（イオンは後半に減少）。</li>
<li><b>信用の買い方も手を引いている</b>：日証金（日本証券金融）の融資残（制度信用の買い）は11/20の255万株から12/29の195万株へ減少。株価は5,265円→約6,100円に戻る途中だった。貸株残（制度信用の売り）は発行済の0.02%前後で、踏み上げの燃料になるほどの売り残も制度信用には無い。</li>
<li><b>見えていないもの</b>：個人の現物買い（新NISA など）、一般信用、機関投資家の借株による空売り残高。これらは空売り残高報告（発行済の0.5%以上を空売りした機関の届け出）などで別に確かめる必要がある。</li>
</ul></div>

<h2>約1ヶ月の累計</h2>
<p class="note">見出しと銘柄名にカーソルを当てる（スマホは押す）と説明が出る。JTの行に色。スマホ幅では右の3列を省略。</p>
<table><thead><tr>
<th class="l" title="時価総額と売買代金は株探・2026-12-30時点。売買代金は終値×出来高の直近20日平均（概算）">銘柄</th>
<th class="l" title="上昇トレンド株は、株探の日足で21営業日の上昇率が最大だった区間。JTは騒動の後">期間</th>
<th title="期間初日の前日終値→最終日の終値">騰落</th>
<th title="現物買−現物売の期間累計（万株）">現物<br>ネット<br>万株</th>
<th title="現物ネット÷期間の出来高">現物ネット<br>÷出来高</th>
<th title="空売り÷期間の出来高。現物ネット÷出来高とほぼ同じになる">空売り<br>÷出来高</th>
<th class="hide-m" title="現物ネット÷発行済株式数">現物ネット<br>÷発行済</th>
<th class="hide-m" title="期間を前半・後半に分けたときの現物ネット（万株）">前半→後半<br>万株</th>
<th class="hide-m" title="信用の買いのネット（新規買−返済売）÷発行済。ほぼゼロなら信用買いは積み上がっていない">信用買<br>ネット<br>÷発行済</th>
</tr></thead><tbody>{"".join(trs)}</tbody></table>

<h2>日ごとの推移</h2>
<p class="note">横軸は期間の営業日。<span class="kpr">株価（期間初日の前日終値からの騰落率）</span>と<span class="knt">現物ネットの累計（発行済に対する%）</span>を同じ縦軸（%）に描いた。縦軸の幅は銘柄ごとに違う。</p>
<div class="grid">{cards}</div>

<h2>JTの日証金残高</h2>
<table><thead><tr><th class="l">日付</th><th title="制度信用の売り方が借りている株">貸株残<br>万株</th><th title="制度信用の買い方が借りているお金で買った株">融資残<br>万株</th><th>貸株残<br>÷発行済</th><th>融資残<br>÷発行済</th></tr></thead><tbody>{nrows}</tbody></table>
<p class="note">株探（日証金の日々の残高）より。12/28の貸株残の跳ね上がりは翌日に元へ戻っている。発行済は20億株。</p>

<h2>やり方と限界</h2>
<div class="def"><ul>
<li><b>データ</b>：松井証券アプリの銘柄詳細→売買分析→過去情報の日次（現物買・新規買・返済買／現物売・新規売・返済売・空売り、千株）。2026-12-30にAIがアプリを操作して読み取り、全日で「買の合計＝売の合計＝出来高」を確かめた。読み取った値は <code>docs/data_jukyu/raw/</code>（信用需給分析と同じ形式）。</li>
<li><b>指標</b>：現物ネット＝現物買−現物売。以前の信用需給分析と同じ定義（現物ネット＋信用買ネット−売りネット＝0 の恒等式が成り立つ）。</li>
<li><b>推計であること</b>：アプリの数字は松井証券での実際の約定ではなく、市場全体の出来高を空売り比率・信用の比率などで振り分けた推計。空売りにはその日のうちに買い戻す高速取引も含まれ、売り残の積み上がりとは読めない。</li>
<li><b>イオンの区間は2025年10〜11月</b>で、JTと比べると約1年前。アプリの過去情報はそこまで遡れた。</li>
<li><b>キオクシア</b>：保存済みの2026年6・7月分は株式分割（1→3）前の単位だったため、この検証では5/1〜6/3をアプリから読み直した分割後の値（<code>docs/data_kensho_aeonfumiage/kioxia_fresh.json</code>）を使った。株探の出来高と一致することを確認済み。</li>
<li><b>下方修正のサイゼリヤ型チェック（AIの判断）</b>：JTの下方修正の理由はロシア子会社の連結除外による損失で、費用増ではない。たばこの値上げも自社で毎年のように決めているため、サイゼリヤ型には当たらない。</li>
<li><b>同じ狙いの人の影響</b>：今回は約1ヶ月の累計を比べただけで、仕込み・出口の売買の前倒しや年ごとの効き目の変化は測っていない。</li>
</ul></div>
<p class="note">2026-12-31掲載、自動更新なし。作成：<code>kensho_aeonfumiage.py</code></p>
</div></body></html>'''
OUT.write_text(html, encoding='utf-8')
for r in res:
    print(r['lab'], r['n'], pct(r['ret'], 0, True), man(r['gn']), pct(r['gnv']), pct(r['urv']), pct(r['gns'], 2), man(r['g1']), man(r['g2']), pct(r['kns'], 2, True))
