# -*- coding: utf-8 -*-
"""イオン型踏み上げトレンド検証（2026-12-30〜31）のページ docs/kensho_aeonfumiage.html を作る。

本人の依頼（2026-12-31）で「天井の何ヶ月前か」に分けた空売り÷出来高だけを出す形に作り直した。
入力：
  docs/data_kensho_aeonfumiage/buckets.json
    松井証券アプリ「売買分析」→過去情報の日次（売の内訳：現物売・新規売・返済売・空売り、千株）から、
    天井（期間中の終値の最高値の日）を基準に20営業日ずつ区切った空売り÷出来高。
    daily に日ごとの [空売り, 売の合計(=出来高)] を残してある。
自動更新なし。  python kensho_aeonfumiage.py
"""
import json, statistics as st
from pathlib import Path

BASE = Path(__file__).parent
DD = BASE / "docs" / "data_kensho_aeonfumiage"
OUT = BASE / "docs" / "kensho_aeonfumiage.html"

D = json.load(open(DD / 'buckets.json', encoding='utf-8'))['stocks']
LABS = [b[0] for b in D[0]['buckets']]
# 上昇の起点日（本人の依頼 2026-12-31「天井の日にちの起点日を書いといて」）：天井の前500営業日（約2年）で配当込み調整済み終値が一番安かった日
ORIG = json.load(open(DD / 'origin.json', encoding='utf-8'))
yd = lambda x: x[2:].replace('-', '/')
for _s in D:
    _o = ORIG[_s['code']]
    _s['span'] = f"起点 {yd(_o['origin'])} → 天井 {yd(_s['peak'])}（{_o['rise']*100:+,.0f}%・{_o['days']}営業日）"

# 略称は正式名に（本人の方針：略語は正式名を併記）
FULL = {'OLC': 'オリエンタルランド', 'AIメカ': 'AIメカテック', 'ユビAI': 'ユビキタスAI', 'Vテク': 'ブイ・テクノロジー',
        'セイコーG': 'セイコーグループ', '古河電': '古河電気工業'}
for _s in D:
    _s['name'] = FULL.get(_s['name'], _s['name'])
SHORT = ['6前', '5前', '4前', '3前', '2前', '1前', '後']


def val(s, i):
    b = s['buckets'][i]
    return b[3] if b[3] is not None and b[2] > 0 else None


def cell(s, i):
    b = s['buckets'][i]; v = val(s, i)
    if v is None:
        return '<td class="num na" title="まだ来ていない、または上場前">—</td>'
    a = min(1, v / 55)
    thin = b[2] < 15
    tip = f'{LABS[i]}：{b[2]}営業日分の空売り÷出来高' + ('（日数が少ない）' if thin else '')
    return (f'<td class="num{" thin" if thin else ""}" style="background:rgba(196,94,70,{a*0.55:.2f})" '
            f'title="{tip}">{v:.0f}</td>')


def phase(s):
    if s['provisional']:
        return 0                               # 今も最高値を更新中
    return 2 if s['after_days'] >= 20 else 1   # 天井から1ヶ月以上 / まだ1ヶ月たっていない


PHASES = ['今も最高値を更新中（12/29〜30が天井）', '天井から1ヶ月たっていない（天井 12/03・19営業日）', '天井から1ヶ月以上たって下がっている']
ORDER = sorted(D, key=lambda s: (phase(s), s['group'] != 'orig', s['peak']))
trs = []
for s in ORDER:
    hl = ' class="hl"' if s['code'] == '2914' else ''
    mark = '<span class="pv" title="12/29〜30に天井＝まだ高値を更新中。天井の位置が後でずれる">※</span>' if s['provisional'] else ''
    rise = f'天井まで約6ヶ月の上昇率 {s["rise"]*100:+.0f}%（{s["start"]}の前日終値→天井の終値）'
    aft = '' if s['after'] is None else f'／天井後{s["after_days"]}営業日の騰落 {s["after"]*100:+.0f}%'
    trs.append(
        f'<tr{hl}><td class="l" title="{rise}{aft}"><a class="kl" href="https://kabutan.jp/stock/chart?code={s["code"]}" target="_blank" rel="noopener" title="株探のチャート（日足）を開く"><b>{s["name"]}</b></a>{mark} <small class="cd">{s["code"]}</small>'
        f'<small>{s["span"]}</small>'
        f'<small class="mc">時価総額 {s["mc"]}・売買代金 {s["tv20"]:,.0f}億円（20日平均）</small></td>'
        + "".join(cell(s, i) for i in range(7)) + '</tr>')

med = []
for i in range(7):
    v = [val(s, i) for s in D if val(s, i) is not None and s['buckets'][i][2] >= 15]
    med.append((st.median(v), len(v)))
medrow = ('<tr class="med"><td class="l"><b>中央値</b><small>15営業日以上そろった銘柄だけ</small></td>'
          + "".join(f'<td class="num" title="{n}銘柄の中央値">{m:.0f}</td>' for m, n in med) + '</tr>')

ok = [s for s in D if val(s, 0) is not None and s['buckets'][0][2] >= 15]
n_down = sum(val(s, 5) < val(s, 0) for s in ok)
af = [s for s in D if val(s, 6) is not None and s['buckets'][6][2] >= 15]
n_af = sum(val(s, 6) < val(s, 5) for s in af)
print('中央値', [round(m, 1) for m, _ in med], '1前<6前', n_down, len(ok), '後<1前', n_af, len(af))

ths = "".join(f'<th title="{t}">{h}</th>' for h, t in zip(SHORT, [
    '天井の日から数えて101〜120営業日前の20営業日', '81〜100営業日前', '61〜80営業日前', '41〜60営業日前',
    '21〜40営業日前', '天井の日を含む直前20営業日', '天井の翌日からの20営業日']))


# ---- 折れ線グラフ（本人の依頼 2026-12-31：1枚に多くても3銘柄、時期・業種が近いものだけまとめる） ----
GROUPS = [   # (区分, 題, 添え書き, 銘柄)  本人の指示 2026-12-31：更新中を上、天井から1ヶ月以上たって下がっているものを下に固める
    (0, 'ソフトウェア・セキュリティ', '3社とも12/30が天井（暫定）', ['3858', '4498', '4475']),
    (0, 'コンサル', '2社とも12/30が天井（暫定）', ['6532', '446A']),
    (0, 'HiJoJo', '12/29が天井（暫定）・上場前の区間はない', ['657A']),
    (1, 'バイオ創薬', '2社とも2026-12-03に天井', ['4588', '4565']),
    (2, 'もとの比較：JT・イオン・オリエンタルランド', '生活に身近な大型株', ['2914', '8267', '4661']),
    (2, 'リクルート', '2026-10-30に天井', ['6098']),
    (2, '半導体メモリ・電子材料・電子部品', '2026年5〜7月に天井', ['285A', '4004', '6976']),
    (2, '電線・基板・製造装置', '2026年5〜6月に天井', ['5801', '6787', '7717']),
    (2, '精密・装置', '2026年8〜10月に天井', ['8050', '6834', '6227']),
    (2, '上場して日の浅い成長株', '2社とも上場前の区間はない', ['278A', '485A']),
]
BYC = {s['code']: s for s in D}
assert sorted(c for _, _, _, cs in GROUPS for c in cs) == sorted(BYC), '全銘柄がどこかのグラフに入っていない'
assert all(phase(BYC[c]) == ph for ph, _, _, cs in GROUPS for c in cs), '区分とグラフの段が合わない'
GW, GH, PL, PR, PT, PB, YMAX = 330, 190, 30, 12, 10, 24, 60
gx = lambda i: PL + i * (GW - PL - PR) / 6
gy = lambda v: PT + (1 - v / YMAX) * (GH - PT - PB)


def chart(title, sub, codes):
    parts = [f'<svg viewBox="0 0 {GW} {GH}" class="lc" role="img" aria-label="{title}の空売り÷出来高の推移">']
    for t in (0, 20, 40, 60):
        parts.append(f'<line x1="{PL}" x2="{GW-PR}" y1="{gy(t):.1f}" y2="{gy(t):.1f}" class="gr"/>'
                     f'<text x="{PL-5}" y="{gy(t)+3.5:.1f}" class="ax" text-anchor="end">{t}</text>')
    xp = (gx(5) + gx(6)) / 2
    parts.append(f'<line x1="{xp:.1f}" x2="{xp:.1f}" y1="{PT}" y2="{GH-PB}" class="pk"/>'
                 f'<text x="{xp:.1f}" y="{PT+8}" class="ax" text-anchor="middle">天井</text>')
    for i, h in enumerate(SHORT):
        parts.append(f'<text x="{gx(i):.1f}" y="{GH-8}" class="ax" text-anchor="middle">{h}</text>')
    mp = " ".join(f"{gx(i):.1f},{gy(m):.1f}" for i, (m, _) in enumerate(med))
    parts.append(f'<polyline points="{mp}" class="md"/>')
    for k, c in enumerate(codes):
        st_ = BYC[c]; vs = [val(st_, i) for i in range(7)]
        seg = []
        for i, v in enumerate(vs + [None]):
            if v is not None:
                seg.append(i)
            elif seg:
                if len(seg) > 1:
                    parts.append('<polyline points="' + " ".join(f"{gx(j):.1f},{gy(vs[j]):.1f}" for j in seg) + f'" class="ln s{k+1}"/>')
                seg = []
        for i, v in enumerate(vs):
            if v is not None:
                thin = st_['buckets'][i][2] < 15
                parts.append(f'<circle cx="{gx(i):.1f}" cy="{gy(v):.1f}" r="4" class="dt s{k+1}{" th" if thin else ""}"/>')
    parts.append('</svg>')
    data = {'labs': LABS, 'med': [round(m, 1) for m, _ in med],
            'ser': [{'n': BYC[c]['name'], 'v': [None if val(BYC[c], i) is None else round(val(BYC[c], i), 1) for i in range(7)],
                     'p': [None if val(BYC[c], i) is None else [round(gx(i), 1), round(gy(val(BYC[c], i)), 1)] for i in range(7)],
                     'x': [('（' + str(BYC[c]['buckets'][i][2]) + '営業日分）') if BYC[c]['buckets'][i][2] < 15 else '' for i in range(7)]} for c in codes]}
    leg = []
    for k, c in enumerate(codes):
        st_ = BYC[c]
        pv = '<span class="pv" title="12/29〜30に天井＝まだ高値を更新中">※</span>' if st_['provisional'] else ''
        aft = '' if st_['after'] is None else f'・天井後{st_["after"]*100:+.0f}%'
        leg.append(f'<div class="lg"><span class="sw s{k+1}"></span><span><a class="kl" href="https://kabutan.jp/stock/chart?code={st_["code"]}" target="_blank" rel="noopener" title="株探のチャート（日足）を開く"><b>{st_["name"]}</b></a>{pv} <small>{st_["code"]}・{st_["span"]}{aft}</small>'
                   f'<small>時価総額 {st_["mc"]}・売買代金 {st_["tv20"]:,.0f}億円（20日平均）</small></span></div>')
    leg.append('<div class="lg"><span class="sw md"></span><span><small>23銘柄の中央値</small></span></div>')
    return (f'<div class="cbox"><div class="ct">{title} <small>{sub}</small></div>'
            f'<div class="plot" data-c=\'{json.dumps(data, ensure_ascii=False)}\'>{"".join(parts)}<div class="tip" hidden></div></div>'
            f'<div class="lgs">{"".join(leg)}</div></div>')


charts = "".join(f'<h3 class="ph">{PHASES[ph]}</h3><div class="cgrid">' + "".join(chart(*g[1:]) for g in GROUPS if g[0] == ph) + '</div>' for ph in range(3))

# ---- 続きの検証（本人の依頼 2026-12-31）：空売り÷出来高が40%を超えた区間がある銘柄の、天井後1・2・3・6ヶ月の騰落率 ----
AF = json.load(open(DD / 'after.json', encoding='utf-8'))
for _c in AF:
    AF[_c]['name'] = BYC[_c]['name']
HM = [0, 1, 2, 3, 6]                       # 天井からの月数（20営業日＝1ヶ月）
HL = ['天井', '1ヶ月後', '2ヶ月後', '3ヶ月後', '半年後']
OVER = [c for c in BYC if AF[c]['mx'] > 40]
UNDER = [c for c in BYC if AF[c]['mx'] <= 40]
RMIN, RMAX = -80, 0
ax2 = lambda m: PL + m / 6 * (GW - PL - PR)
ay2 = lambda v: PT + (RMAX - v) / (RMAX - RMIN) * (GH - PT - PB)


def rets(c):
    return [0.0] + AF[c]['rets']


def gmed(codes, k):
    xs = sorted(rets(c)[k] for c in codes if rets(c)[k] is not None)
    if not xs:
        return None, 0
    n = len(xs)
    return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2), n


def chart2(title, sub, series, legend):
    """series: [(名前, [値×5], [メモ×5], 線の種類)]"""
    parts = [f'<svg viewBox="0 0 {GW} {GH}" class="lc" role="img" aria-label="{title}">']
    for t in range(RMIN, RMAX + 1, 20):
        parts.append(f'<line x1="{PL}" x2="{GW-PR}" y1="{ay2(t):.1f}" y2="{ay2(t):.1f}" class="gr"/>'
                     f'<text x="{PL-5}" y="{ay2(t)+3.5:.1f}" class="ax" text-anchor="end">{t}</text>')
    for m, h in zip(HM, HL):
        parts.append(f'<text x="{ax2(m):.1f}" y="{GH-8}" class="ax" text-anchor="{"start" if m == 0 else "middle"}">{h if m else "天井"}</text>')
    ser = []
    for k, (nm, vs, memo, cls) in enumerate(series):
        pts = [(ax2(m), ay2(v)) if v is not None else None for m, v in zip(HM, vs)]
        run = [q for q in pts if q is not None]
        parts.append('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in run) + f'" class="ln {cls}"/>')
        for q in pts[1:]:
            if q:
                parts.append(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="4" class="dt {cls}"/>')
        ser.append({'n': nm, 'v': [None if v is None else round(v, 1) for v in vs],
                    'p': [None if q is None else [round(q[0], 1), round(q[1], 1)] for q in pts], 'x': memo})
    parts.append('</svg>')
    data = {'labs': HL, 'ser': ser, 'skip0': 1}
    return (f'<div class="cbox"><div class="ct">{title} <small>{sub}</small></div>'
            f'<div class="plot" data-c=\'{json.dumps(data, ensure_ascii=False)}\'>{"".join(parts)}<div class="tip" hidden></div></div>'
            f'<div class="lgs">{legend}</div></div>')


def lg_stock(c, k):
    st_, a = BYC[c], AF[c]
    last = f'最新（12/30・天井から{a["last"]}営業日）{a["lastret"]:+.0f}%'
    return (f'<div class="lg"><span class="sw s{k}"></span><span><a class="kl" href="https://kabutan.jp/stock/chart?code={c}" target="_blank" rel="noopener" title="株探のチャート（日足）を開く"><b>{st_["name"]}</b></a>'
            f' <small>{c}・{st_["span"]}・空売り最大{a["mx"]:.0f}%・{last}</small>'
            f'<small>時価総額 {st_["mc"]}・売買代金 {st_["tv20"]:,.0f}億円（20日平均）</small></span></div>')


def stock_chart(title, sub, codes):
    series = [(AF[c]['name'], rets(c), [''] + [f'（{d}）' if d else '' for d in AF[c]['dates']], f's{k+1}') for k, c in enumerate(codes)]
    return chart2(title, sub, series, "".join(lg_stock(c, k + 1) for k, c in enumerate(codes)))


MO = [gmed(OVER, k) for k in range(5)]
MU = [gmed(UNDER, k) for k in range(5)]
cmp_chart = chart2('中央値の比較', '40%を超えた銘柄 と 超えなかった銘柄', [
    ('40%を超えた銘柄の中央値', [m for m, n in MO], ['' if not n else f'（{n}銘柄）' for m, n in MO], 's1'),
    ('超えなかった銘柄の中央値', [m for m, n in MU], ['' if not n else f'（{n}銘柄）' for m, n in MU], 's2')],
    f'<div class="lg"><span class="sw s1"></span><span>空売り÷出来高が40%を超えた区間がある銘柄の中央値 <small>{len(OVER)}銘柄。測れる銘柄数は1ヶ月後{MO[1][1]}・2ヶ月後{MO[2][1]}・3ヶ月後{MO[3][1]}・半年後{MO[4][1]}</small></span></div>'
    f'<div class="lg"><span class="sw s2"></span><span>超えなかった銘柄の中央値 <small>{len(UNDER)}銘柄。測れる銘柄数は1ヶ月後{MU[1][1]}・2ヶ月後{MU[2][1]}・3ヶ月後{MU[3][1]}・半年後{MU[4][1]}</small></span></div>')
AGROUPS = [('イオン・オリエンタルランド・リクルート', '生活・サービスの大型株', ['8267', '4661', '6098']),
           ('太陽誘電・メイコー・セイコーグループ', '電子部品・基板・精密（5〜8月に天井）', ['6976', '6787', '8050'])]
assert sorted(c for _, _, cs in AGROUPS for c in cs) == sorted(c for c in OVER if AF[c]['rets'][0] is not None)
after_charts = cmp_chart + "".join(stock_chart(*g) for g in AGROUPS)
NOT_YET = [c for c in OVER if AF[c]['rets'][0] is None]
not_yet = "、".join(f'<a class="kl" href="https://kabutan.jp/stock/chart?code={c}" target="_blank" rel="noopener">{BYC[c]["name"]}</a>'
                    f'（{c}・天井 {BYC[c]["peak"][5:].replace("-", "/")}・空売り最大{AF[c]["mx"]:.0f}%・12/30まで{AF[c]["last"]}営業日で{AF[c]["lastret"]:+.0f}%・時価総額 {BYC[c]["mc"]}・売買代金 {BYC[c]["tv20"]:,.0f}億円（20日平均））'
                    for c in NOT_YET)


# ---- 切り替え先：天井前後1年の日次（本人の依頼 2026-12-31「直近6ヶ月と天井後の6ヶ月両方を計測して、それを一つの銘柄だけで、折れ線グラフにして、さらに、株価の値動きも重ねて」） ----
D6 = json.load(open(DD / 'daily6.json', encoding='utf-8'))['stocks']
DW, PL6, PR6 = 660, 46, 12
PT1, PH1, GAP6, PH2, PB6 = 10, 150, 22, 120, 26
DH = PT1 + PH1 + GAP6 + PH2 + PB6
RMAX6 = 80


def ma(vals, n=20):
    out = []
    for i in range(len(vals)):
        w = [v for v in vals[max(0, i - n + 1):i + 1] if v is not None]
        out.append(sum(w) / len(w) if len(w) >= 10 else None)
    return out


def share(rows):
    u = sum(r[2] for r in rows if r[2] is not None); t = sum(r[3] for r in rows if r[3] is not None)
    return u / t * 100 if t else None


import math


def dchart(st, pfx=''):
    rows = st['rows']; n = len(rows)
    pk = [r[0] for r in rows].index(st['peak'])
    X = lambda i: PL6 + i * (DW - PL6 - PR6) / (n - 1)
    pr = [r[1] for r in rows]
    prv = [v for v in pr if v is not None]
    lo, hi = min(prv), max(prv); padp = (hi - lo) * 0.08; lo -= padp; hi += padp
    Y1 = lambda v: PT1 + (hi - v) / (hi - lo) * PH1
    y2top = PT1 + PH1 + GAP6
    day = [None if r[3] in (None, 0) else r[2] / r[3] * 100 for r in rows]
    # 本人の指示 2026-12-31：0〜80%固定だと20〜40%の動きがつぶれるので、銘柄ごとに値のある範囲へ寄せる
    #   範囲は20日平均の線に合わせ、そこからはみ出す毎日の値は枠の端で切る
    m20 = [None if rows[i][0] is None else v for i, v in enumerate(ma(day))]   # まだ来ていない日・上場前は空ける
    dv = [v for v in m20 if v is not None]
    rlo = max(0, math.floor((min(dv) - 3) / 5) * 5); rhi = math.ceil((max(dv) + 3) / 5) * 5
    rstep = 5
    Y2 = lambda v: y2top + (rhi - v) / (rhi - rlo) * PH2
    P = [f'<clipPath id="cp{pfx}{st["code"]}"><rect x="{PL6}" y="{y2top}" width="{DW-PL6-PR6}" height="{PH2}"/></clipPath>']
    # 目盛り（株価）
    step = 10 ** math.floor(math.log10((hi - lo) / 3)); 
    for mlt in (1, 2, 5, 10):
        if (hi - lo) / (step * mlt) <= 5: step *= mlt; break
    v = math.ceil(lo / step) * step
    while v <= hi:
        P.append(f'<line x1="{PL6}" x2="{DW-PR6}" y1="{Y1(v):.1f}" y2="{Y1(v):.1f}" class="gr"/><text x="{PL6-5}" y="{Y1(v)+3.5:.1f}" class="ax" text-anchor="end">{v:,.0f}</text>')
        v += step
    for t in range(math.ceil(rlo / rstep) * rstep, rhi + 1, rstep):
        P.append(f'<line x1="{PL6}" x2="{DW-PR6}" y1="{Y2(t):.1f}" y2="{Y2(t):.1f}" class="gr"/><text x="{PL6-5}" y="{Y2(t)+3.5:.1f}" class="ax" text-anchor="end">{t}%</text>')
    P.append(f'<text x="{PL6}" y="{PT1-1}" class="ax">株価（円）</text><text x="{PL6}" y="{y2top-4}" class="ax">空売り÷出来高</text>')
    # 天井の縦線と月の目盛り
    P.append(f'<line x1="{X(pk):.1f}" x2="{X(pk):.1f}" y1="{PT1}" y2="{y2top+PH2}" class="pk"/>')
    for k in range(-6, 7):
        i = pk + 20 * k
        if 0 <= i < n:
            lab = '天井' if k == 0 else (f'{k:+d}ヶ月' if abs(k) % 2 == 0 or k in (-1, 1) else '')
            if lab:
                anc = 'end' if i > n - 15 else ('start' if i < 15 else 'middle')
                P.append(f'<text x="{X(i):.1f}" y="{DH-8}" class="ax" text-anchor="{anc}">{lab}</text>')
            P.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{y2top+PH2}" y2="{y2top+PH2+4}" class="gr"/>')
    def poly(vals, Y, cls):
        seg, out = [], []
        for i, v in enumerate(vals + [None]):
            if v is not None: seg.append(f'{X(i):.1f},{Y(v):.1f}')
            elif seg:
                out.append(f'<polyline points="{" ".join(seg)}" class="{cls}"/>'); seg = []
        return "".join(out)
    P.append(poly(pr, Y1, 'pl'))
    P.append(f'<g clip-path="url(#cp{pfx}{st["code"]})">' + poly(day, Y2, 'dl') + '</g>')
    P.append(poly(m20, Y2, 'ml'))
    data = {'d': [r[0] for r in rows], 'p': pr, 'r': [None if v is None else round(v, 1) for v in day],
            'm': [None if v is None else round(v, 1) for v in m20], 'pk': pk, 'n': n}
    bef, aft = share(rows[:pk + 1]), share(rows[pk + 1:])
    na = sum(1 for r in rows[pk + 1:] if r[0])           # 天井の後に来ている営業日数
    lastp = [v for v in pr[pk + 1:] if v is not None]
    chg = (lastp[-1] / pr[pk] - 1) * 100 if lastp else None
    nmiss = sum(1 for r in rows if r[0] and r[2] is None)
    alab = '天井後6ヶ月' if na >= 120 else f'天井後{na}営業日'
    stat = (f'<div class="dstat"><span>天井前6ヶ月の空売り <b>{bef:.0f}%</b></span>'
            + (f'<span>{alab}の空売り <b>{aft:.0f}%</b></span><span>{alab}の株価 <b>{chg:+.0f}%</b></span>' if na and aft is not None else '<span>天井の後はまだ来ていない</span>')
            + (f'<span class="na">空売りの数字が未読の日 {nmiss}日</span>' if nmiss else '')
            + ('<span class="na">※今も最高値を更新中で天井は暫定</span>' if st.get('prov') else '') + '</div>'
            '<div class="dlg in"><span><i style="border-color:var(--s2);opacity:.4"></i>空売り÷出来高（毎日の値）</span><span><i style="border-color:var(--s2)"></i>同・20営業日の移動平均（その日までの20日分の平均）</span></div>')
    head = (f'<div class="ct"><a class="kl" href="https://kabutan.jp/stock/chart?code={st["code"]}" target="_blank" rel="noopener" title="株探のチャート（日足）を開く"><b>{st["name"]}</b></a>'
            f' <small>{st["code"]}・起点 {yd(st["origin"])} → 天井 {yd(st["peak"])}（{st["rise"]*100:+,.0f}%）・時価総額 {st["mc"]}・売買代金 {st["tv20"]:,}億円（直近20日平均・12/30まで）</small></div>')
    return (f'<div class="dbox">{head}{stat}<div class="dplot" data-c=\'{json.dumps(data)}\'>'
            f'<svg viewBox="0 0 {DW} {DH}" class="dc" role="img" aria-label="{st["name"]}の株価と空売り÷出来高">{"".join(P)}</svg><div class="tip" hidden></div></div></div>')


daily_cards = "".join(dchart(st) for st in D6)

# ---- 切り替え先その2：23銘柄の天井前後1年の日次（本人の依頼 2026-12-31「天井1年ごとパターンについては、最初の、23銘柄の方についても同じようにやってみてほしい」）
D23 = json.load(open(DD / 'daily23.json', encoding='utf-8'))['stocks']
BYC23 = {x['code']: x for x in D}
for _s in D23:
    _s['name'] = FULL.get(_s['name'], _s['name'])
d23_parts = []
for ph, title in enumerate(PHASES):
    sts = [x for x in ORDER if phase(x) == ph]
    if not sts: continue
    d23_parts.append(f'<h3 class="ph">{title}（{len(sts)}銘柄）</h3>')
    d23_parts += [dchart(next(z for z in D23 if z['code'] == x['code']), 'b') for x in sts]
d23_cards = "".join(d23_parts)
d23_miss = sum(1 for z in D23 for r in z['rows'] if r[0] and r[2] is None)
d23_missn = "・".join(f"{z['name']} {sum(1 for r in z['rows'] if r[0] and r[2] is None)}日" for z in D23 if any(r[0] and r[2] is None for r in z['rows']))


def dsum(st):
    r = st['rows']; pk = [x[0] for x in r].index(st['peak'])
    sr = [x[2] / x[3] * 100 for x in r]; px = [x[1] for x in r]
    fw = [px[k + 20] / px[k] - 1 for k in range(len(px) - 20)]
    import statistics as _s
    return dict(name=st['name'], bef=share(r[:pk + 1]), aft=share(r[pk + 1:]), pre20=share(r[pk - 19:pk + 1]),
                post20=share(r[pk + 1:pk + 21]), cf=_s.correlation(sr[:len(fw)], fw), cl=_s.correlation(sr, px))
DS = [dsum(st) for st in D6]
n_up = sum(d['aft'] > d['bef'] for d in DS)
up_lo, up_hi = min(d['aft'] - d['bef'] for d in DS), max(d['aft'] - d['bef'] for d in DS)
cf_txt = "・".join(f"{d['name']} {d['cf']:+.2f}" for d in DS)
cl_txt = "・".join(f"{d['name']} {d['cl']:+.2f}" for d in DS)
pre_txt = "・".join(f"{d['name']} {d['pre20']:.0f}%→{d['post20']:.0f}%" for d in DS)
daily_sum = f'''<div class="key"><b>まとめ（AIの集計と解釈）</b><ul>
<li><b>天井の後のほうが空売りの割合が高い</b>：{len(DS)}銘柄中{n_up}銘柄で、天井後6ヶ月の空売り÷出来高が天井前6ヶ月より高かった（{up_lo:+.0f}〜{up_hi:+.0f}ポイント）。下げが始まってから空売りが増える形で、天井の前に空売りが積み上がる形ではない。</li>
<li><b>天井をはさんだ1ヶ月ずつ</b>（天井前20営業日→天井後20営業日）：{pre_txt}。サンリオ・エニーカラーは天井の直後にいったん下がり、任天堂・IHI・三菱重工・川崎重工は天井の直後から上がった。</li>
<li><b>空売りの多い日のあとに株価が上がる（踏み上げ）とも下がるとも言えない</b>：その日の空売りの割合と、その日から20営業日後までの株価の騰落率の相関係数（−1〜+1。0に近いほど関係がない）は {cf_txt}。三菱重工以外はほぼ0。</li>
<li><b>株価が高い時期ほど空売りの割合が低い銘柄もある</b>：空売りの割合と株価の水準の相関係数は {cl_txt}。サンリオ・三菱重工では「株価が高いところで空売りが少なく、下がってから増える」が比較的はっきりしている。ただし上の項目のとおり、空売りの割合を見て先回りできる関係ではない。</li>
<li><b>同じことを考える人がいたとき</b>：天井の後に空売りが増えるのは株価が下がったあとの動きで、空売りの割合が上がったのを見てから売っても、すでに下げの途中から入ることになる。逆に「空売りが増えた＝踏み上げが来る」と見て買う人がいれば、この6銘柄ではその買いは報われていない。</li>
</ul></div>'''
def sh23(rs):
    rs = [x for x in rs if x[0] and x[2] is not None]
    return (sum(x[2] for x in rs) / sum(x[3] for x in rs) * 100, len(rs)) if rs else (None, 0)


def dsum23(z):
    import statistics as _s
    r = z['rows']; pk = [x[0] for x in r].index(z['peak'])
    b, nb = sh23(r[:pk + 1]); a, na = sh23(r[pk + 1:]); p1, _ = sh23(r[pk - 19:pk + 1]); q1, nq = sh23(r[pk + 1:pk + 21])
    post = sum(1 for x in r[pk + 1:] if x[0])
    v = [x for x in r if x[0] and x[2] is not None]
    sr = [x[2] / x[3] * 100 for x in v]; px = [x[1] for x in v]
    fw = [px[k + 20] / px[k] - 1 for k in range(len(px) - 20)]
    return dict(name=z['name'], bef=b, aft=a, na=na, post=post, pre20=p1, post20=q1, nq=nq,
                cf=_s.correlation(sr[:len(fw)], fw) if len(fw) > 30 else None,
                cl=_s.correlation(sr, px) if len(sr) > 30 else None)


DS23 = [dsum23(z) for z in D23]


def ba23(d):
    f = '.1f' if round(d['bef']) == round(d['aft']) else '.0f'
    return f"{d['name']} {d['bef']:{f}}→{d['aft']:{f}}%"
# 天井後の比較は、天井後の日が19日以上あり、その8割以上を読めている銘柄だけ
CMP23 = [d for d in DS23 if d['na'] >= 19 and d['na'] >= 0.8 * d['post']]
up23 = [d for d in CMP23 if d['aft'] > d['bef']]; dn23 = [d for d in CMP23 if d['aft'] <= d['bef']]
noaft23 = [d['name'] for d in DS23 if d['post'] < 19]
part23 = [d['name'] for d in DS23 if d['post'] >= 19 and d not in CMP23]
CF23 = [d for d in DS23 if d['cf'] is not None]; CL23 = [d for d in DS23 if d['cl'] is not None]
cfp = sum(d['cf'] > 0 for d in CF23); clm = sum(d['cl'] < 0 for d in CL23)
cf_med = sorted(d['cf'] for d in CF23)[len(CF23) // 2]
cf_top = sorted(CF23, key=lambda d: -d['cf'])[:3]; cl_top = sorted(CL23, key=lambda d: d['cl'])[:3]
d23_sum = f'''<div class="key"><b>まとめ（AIの集計と解釈）</b><ul>
<li><b>天井の後に空売りの割合が上がるかは半々</b>：天井後の日を十分に読めている{len(CMP23)}銘柄のうち、天井後の空売り÷出来高が天井前6ヶ月より高かったのは{len(up23)}銘柄（{"・".join(ba23(d) for d in up23)}）、低かったのは{len(dn23)}銘柄（{"・".join(ba23(d) for d in dn23)}）。6銘柄のタブでは6銘柄すべてで高くなったが、23銘柄に広げるとその形は崩れる。</li>
<li><b>比べられなかった銘柄</b>：{"・".join(noaft23)}は今も最高値を更新中などで天井の後がほぼない。{("・".join(part23) + "は天井後の空売りをまだ一部しか読めていない（読み取り中）。") if part23 else ""}</li>
<li><b>空売りの多い日のあと</b>：その日の空売りの割合と20営業日後までの株価の騰落率の相関係数（−1〜+1。0に近いほど関係がない）は、{len(CF23)}銘柄中{cfp}銘柄でプラス、真ん中の値は{cf_med:+.2f}。高い順に{"・".join(f"{d['name']} {d['cf']:+.2f}" for d in cf_top)}。プラス（空売りが多い日のあとに上がりやすい＝踏み上げ寄り）に傾いてはいるが、どれも弱く、20日先の騰落率は隣り合う日でほぼ重なるため、見かけより偶然の影響が大きい（AIの解釈）。</li>
<li><b>株価が高い時期ほど空売りの割合が低い</b>：空売りの割合と株価の水準の相関係数は{len(CL23)}銘柄中{clm}銘柄でマイナス。強い順に{"・".join(f"{d['name']} {d['cl']:+.2f}" for d in cl_top)}。6銘柄のタブのサンリオ・三菱重工と同じく「上がっている間は空売りが少なく、下がると増える」銘柄が多い。</li>
<li><b>同じことを考える人がいたとき</b>：「天井の後は空売りが増える」は23銘柄では半々なので、空売りの割合の上昇を天井の合図として売る人がいても当たり外れが大きい。逆に「空売りが多い＝踏み上げが来る」と買う人には、相関がわずかにプラスなぶん少し分があるように見えるが、弱すぎて手数料や同じ狙いの買いの先回りで消える程度とみる（AIの解釈）。</li>
</ul></div>'''
daily_names = "・".join(st['name'] for st in D6)
daily_left = "・".join(n for c, n in [('8136', 'サンリオ'), ('7974', '任天堂'), ('5032', 'エニーカラー'), ('7013', 'IHI'), ('7011', '三菱重工'), ('7012', '川崎重工')] if c not in {st['code'] for st in D6})

html = f'''<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>イオン型踏み上げトレンド検証 — 天井の何ヶ月前に空売りが多いか</title>
<style>
:root{{--bg:#F6F6F2;--surface:#fff;--surface-2:#EFEFE9;--line:#DBDBD2;--line-soft:#E8E8E1;--ink:#1B2026;--ink-2:#4E5560;--ink-3:#7C838D;--brass:#9C6B18;--hl:#F2EDE0}}
:root[data-theme="dark"]{{--bg:#12161A;--surface:#191E24;--surface-2:#20262D;--line:#2E353D;--line-soft:#252C33;--ink:#E9E7E1;--ink-2:#A8AEB6;--ink-3:#79808A;--brass:#DCA946;--hl:#242019}}
*{{box-sizing:border-box}}
body{{background:var(--bg);color:var(--ink);font-family:"Zen Kaku Gothic New","Hiragino Kaku Gothic ProN","Yu Gothic",system-ui,sans-serif;font-size:15px;line-height:1.8;margin:0}}
.wrap{{max-width:900px;margin:0 auto;padding:0 18px 80px}}
h1{{font-size:clamp(21px,4vw,30px);margin:32px 0 6px}} h2{{font-size:19px;margin:34px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
.eyebrow{{font-size:11.5px;letter-spacing:.18em;color:var(--brass);font-weight:700}}
.sub{{color:var(--ink-2);font-size:14px}}
.def{{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--brass);padding:10px 16px;font-size:13.5px;margin:12px 0}}
.def li,.key li{{margin:3px 0}}
.key{{background:var(--surface);border:1px solid var(--line);padding:12px 16px;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:13px;background:var(--surface);table-layout:fixed}}
col.c0{{width:40%}}
th,td{{border-bottom:1px solid var(--line-soft);padding:4px 5px;text-align:right;vertical-align:middle}}
th{{background:var(--surface-2);font-weight:700;font-size:12px;line-height:1.3;cursor:help}}
td.l,th.l{{text-align:left;vertical-align:top}} td[title]{{cursor:help}}
td small{{color:var(--ink-3);font-size:11px;display:block;line-height:1.35}} td small.cd{{display:inline}}
.num{{font-family:"IBM Plex Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums;font-size:14px}}
td.na{{color:var(--ink-3)}} td.thin{{font-style:italic;opacity:.75}}
tr.hl td.l{{background:var(--hl)}} tr.med td{{border-top:2px solid var(--line);font-weight:700}}
tr.sep td{{background:var(--surface-2);font-size:12px;color:var(--ink-2);text-align:left;font-weight:700}}
.pv{{color:var(--brass);cursor:help}}
.note{{color:var(--ink-3);font-size:12.5px}}
.raw{{border-left:3px solid var(--ink-3);padding:4px 12px;color:var(--ink-2);font-size:13.5px;margin:8px 0}}
a{{color:var(--ink)}}
@media (max-width:600px){{.wrap{{padding:0 6px 60px}} col.c0{{width:31%}} th,td{{padding:3px 1px}} th{{font-size:10.5px}} .num{{font-size:12px}} td small{{font-size:9.5px}} td b{{font-size:12px}}}}
.viz{{--s1:#257de0;--s2:#f47230;--s3:#00b894;--md:#9a9a9a}}
:root[data-theme="dark"] .viz{{--s1:#338ced;--s2:#e76624;--s3:#00a888;--md:#8a8f96}}
.cgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}}
.cbox{{background:var(--surface);border:1px solid var(--line);padding:8px 10px}}
.ct{{font-size:14px;font-weight:700;line-height:1.4}} .ct small{{color:var(--ink-3);font-weight:400;font-size:11.5px}}
.plot{{position:relative}}
.lc{{width:100%;height:auto;display:block;touch-action:pan-y}}
.lc .gr{{stroke:var(--line-soft)}} .lc .ax{{fill:var(--ink-3);font-size:10px;font-family:ui-monospace,monospace}}
.lc .pk{{stroke:var(--ink-3);stroke-dasharray:3 3}}
.lc .md{{fill:none;stroke:var(--md);stroke-width:1.5;stroke-dasharray:4 3}}
.lc .ln{{fill:none;stroke-width:2;stroke-linejoin:round}}
.lc .dt{{stroke:var(--surface);stroke-width:2}} .lc .dt.th{{fill:var(--surface)!important;stroke-width:2}}
.lc .s1{{stroke:var(--s1)}} .lc .dt.s1{{fill:var(--s1);stroke:var(--surface)}} .lc .dt.s1.th{{stroke:var(--s1)}}
.lc .s2{{stroke:var(--s2)}} .lc .dt.s2{{fill:var(--s2);stroke:var(--surface)}} .lc .dt.s2.th{{stroke:var(--s2)}}
.lc .s3{{stroke:var(--s3)}} .lc .dt.s3{{fill:var(--s3);stroke:var(--surface)}} .lc .dt.s3.th{{stroke:var(--s3)}}
.lc .ring{{fill:none;stroke-width:2.5;pointer-events:none}}
.tip{{position:absolute;top:4px;background:var(--surface-2);border:1px solid var(--line);padding:4px 8px;font-size:12px;line-height:1.5;pointer-events:none;white-space:nowrap;z-index:2}}
.tip i{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px}}
a.kl{{color:var(--ink);text-decoration:underline;text-decoration-color:var(--ink-3);text-underline-offset:3px}} a.kl:hover{{text-decoration-color:var(--ink)}}
.lgs{{margin-top:4px}} .lg{{display:flex;gap:6px;align-items:flex-start;font-size:12.5px;line-height:1.4;margin:3px 0}}
.lg small{{color:var(--ink-3);font-size:11px;display:block}} .lg b+small,.lg .pv+small{{display:inline}}
.sw{{flex:0 0 14px;height:3px;margin-top:8px;border-radius:2px}} .sw.s1{{background:var(--s1)}} .sw.s2{{background:var(--s2)}} .sw.s3{{background:var(--s3)}}
.sw.md{{background:repeating-linear-gradient(90deg,var(--md) 0 4px,transparent 4px 7px)}}
h3.ph{{font-size:14.5px;margin:16px 0 8px;padding-left:8px;border-left:3px solid var(--ink-3)}}
details.tbl{{margin-top:18px}} details.tbl summary{{cursor:pointer;font-weight:700;font-size:14px}}
@media (max-width:600px){{.cgrid{{grid-template-columns:1fr}}}}
.pager{{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 14px}}
.pager button{{font:inherit;font-size:13px;padding:6px 12px;border:1px solid var(--line);background:var(--surface);color:var(--ink-2);cursor:pointer}}
.pager button[aria-pressed="true"]{{background:var(--ink);color:var(--bg);border-color:var(--ink);font-weight:700}}
.dbox{{background:var(--surface);border:1px solid var(--line);padding:8px 10px;margin:0 0 14px}}
.dstat{{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--ink-2);margin:2px 0 2px}}
.dplot{{position:relative}} .dc{{width:100%;height:auto;display:block;touch-action:pan-y}}
.dc .gr{{stroke:var(--line-soft)}} .dc .ax{{fill:var(--ink-3);font-size:10px;font-family:ui-monospace,monospace}}
.dc .pk{{stroke:var(--ink-3);stroke-dasharray:3 3}}
.dc .pl{{fill:none;stroke:var(--ink);stroke-width:1.6}}
.dc .dl{{fill:none;stroke:var(--s2);stroke-width:1;opacity:.25}}
.dc .ml{{fill:none;stroke:var(--s2);stroke-width:2.2}}
.dc .cross{{stroke:var(--ink-3);stroke-width:1}}
.dlg{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:12px;color:var(--ink-2);margin:4px 0 10px}}
.dlg i{{display:inline-block;width:16px;height:0;border-top:2px solid;vertical-align:middle;margin-right:5px}}
.dstat .na{{color:var(--ink-3)}}
.dlg.in{{margin:2px 0 0;font-size:11.5px}}
</style></head><body><div class="wrap viz">
<div class="pager" role="group" aria-label="表示の切り替え"><button type="button" data-p="main" aria-pressed="true">23銘柄の比較（1ヶ月ずつ）</button><button type="button" data-p="d23" aria-pressed="false">23銘柄の天井前後1年（日ごと）</button><button type="button" data-p="daily" aria-pressed="false">天井前後1年の日ごとの推移（6銘柄）</button></div>
<section id="p-main">
<div class="eyebrow">仮説検証 · 2026-12-31</div>
<h1>イオン型踏み上げトレンド検証 — 天井の何ヶ月前に空売りが多いか</h1>
<p class="sub">上昇トレンドの天井の前後を1ヶ月（20営業日）ずつに分け、出来高のうち空売りが何%だったかを23銘柄で並べた。もとの7銘柄（JT・イオン・オリエンタルランドなど）に、騰落率タブの上昇率ランキング上位20銘柄を足している（重なりを除いて23銘柄）。</p>
<div class="raw"><b>本人の依頼（原文ママ）</b>：「上昇トレンドの天井の何ヶ月間かを何ヶ月前っていう風に分けた上でそれぞれ検証してほしい。…出来高に対する割合だけしか見ないでいいや。だからこれしか出力しないでいいよ。でも裏では、足し算合ってるかどうかの確認はしといてね。」「現在、騰落率タブの上昇率ランキングに載ってる株について、上位20位分調べて」（範囲は6ヶ月＋天井後1ヶ月と回答）</div>

<h2>まとめ（AIの集計と解釈）</h2>
<div class="key"><ul>
<li><b>天井に近づくほど空売りの割合は下がる</b>：23銘柄の中央値は 6ヶ月前{med[0][0]:.0f}% → 1ヶ月前{med[5][0]:.0f}% → 天井後1ヶ月{med[6][0]:.0f}%。{len(ok)}銘柄中{n_down}銘柄で1ヶ月前のほうが6ヶ月前より低い。天井の直前に空売りが積み上がって踏み上げで終わる、という形は見えない。</li>
<li><b>天井後の動きはまちまち</b>（{len(af)}銘柄中{n_af}銘柄で低下）。<b>水準は銘柄ごとにほぼ決まっていて</b>、天井前の空売りの多さと天井後の下げ幅にもはっきりした関係はない。</li>
<li><b>続きの検証</b>：空売りが40%を超えた{len(OVER)}銘柄は、天井後1〜2ヶ月の下げが超えなかった銘柄より小さい（1ヶ月後の中央値 {MO[1][0]:+.0f}% 対 {MU[1][0]:+.0f}%）が、3ヶ月後・半年後は差がない。大型株が多いことによる差とみられる（<a href="#after">下の節</a>）。</li>
<li><b>JT</b>は6区間とも26〜37%で中央値並み。騒動の日を含む1ヶ月前は{val(next(s for s in D if s["code"]=="2914"),5):.0f}%で、イオン・オリエンタルランドのような「空売りが特に多い」形ではない。</li>
</ul></div>

<h2>空売り÷出来高（%）の推移</h2>
<p class="note">横軸は天井からの位置（6前＝天井の6ヶ月前の20営業日 … 1前＝天井の日を含む直前の20営業日、後＝天井の翌日からの20営業日）。縦軸は各区間の合計の 空売り÷出来高（%）で、どのグラフも0〜60%で揃えた。点線は23銘柄の中央値。白抜きの点は日数が15営業日に満たない区間。線や点に指を置く（カーソルを当てる）と、いちばん近い点の銘柄名と数字が出る。銘柄名を押すと株探のチャート（日足）が別タブで開く。※は天井がまだ決まっていない銘柄。1枚にまとめたのは時期か業種が近い銘柄だけ（多くても3銘柄）。今も最高値を更新中の銘柄を上、天井から1ヶ月以上たって下がっている銘柄を下にまとめた。</p>
{charts}

<details class="tbl"><summary>数字の表で見る</summary>
<p class="note">濃いほど空売りが多い。見出し・銘柄名・数字にカーソルを当てる（スマホは押す）と説明が出る。JTの銘柄名に色。</p>
<table><colgroup><col class="c0"><col><col><col><col><col><col><col></colgroup>
<thead><tr><th class="l" title="時価総額は株探・2026-12-30時点。売買代金は終値×出来高の直近20営業日平均（概算）">銘柄</th>{ths}</tr></thead><tbody>
{"".join(f'<tr class="sep"><td colspan="8">{PHASES[ph]}</td></tr>' + "".join(t for t, s in zip(trs, ORDER) if phase(s) == ph) for ph in range(3))}
{medrow}
</tbody></table>
</details>

<h2>結論（ここからAIの集計と解釈）</h2>
<div class="key"><ul>
<li><b>天井に近づくほど空売りの割合は下がる傾向</b>：中央値は6ヶ月前 {med[0][0]:.0f}% → 1ヶ月前 {med[5][0]:.0f}%。6ヶ月前と1ヶ月前がそろう{len(ok)}銘柄のうち{n_down}銘柄で1ヶ月前のほうが低い。「天井の直前に空売りが積み上がり、それが踏み上げで燃え尽きて天井になる」という形は、この数字の平均像からは見えない。ただし空売りが減るのは、売り方が諦めて新しく売らなくなったのか、買いが増えて出来高がふくらみ割合が薄まったのかは、この数字だけでは区別できない。</li>
<li><b>天井の後の1ヶ月は銘柄によってまちまち</b>：{len(af)}銘柄のうち{n_af}銘柄で1ヶ月前より下がり、残りは上がった。天井を過ぎて空売りが一斉に増える、という形でもない。</li>
<li><b>水準は銘柄ごとにほぼ決まっている</b>：オリエンタルランド・セイコーG・ベイカレント・メイコーは40〜55%、PowerX・テラドローン・HiJoJoは10%前後。上場して間もない銘柄が低いのは、制度信用で空売りできない時期があるためとみられる（推測・未確認）。<b>銘柄同士を水準で比べるより、同じ銘柄の中での変化を見るほうが意味がある</b>。</li>
<li><b>天井前の空売りが少ないほど天井後に崩れにくい、とは言えない</b>：1ヶ月前の空売りが7%のPowerXは天井後1ヶ月で−52%、48%のオリエンタルランドは−12%。28%台の太陽誘電・オンコリスも−61%・−62%で、空売りの割合と天井後の下げ幅にははっきりした関係が見えない。</li>
<li><b>JT</b>：1ヶ月前（ロシア子会社の騒動の日を含む）は{val(next(s for s in D if s["code"]=="2914"),5):.0f}%で、23銘柄の中央値と同じくらい。2ヶ月前の37%が6区間で最も高かった。</li>
<li><b>同じ狙いの人の影響（AIの判断）</b>：東証全体の空売り比率の「高すぎると底」という見方は広く知られているが、個別株の空売りの割合が天井前に下がることを売りの合図に使う話はほとんど見当たらなかった（2026-12-31にWeb検索1回の範囲。参照：<a href="https://gentosha-go.com/articles/-/16232" target="_blank" rel="noopener">幻冬舎ゴールドオンライン</a>、<a href="https://www.ebc.com/jp/forex/301596.html" target="_blank" rel="noopener">EBC</a>）。この傾向で売る人が増えれば、天井の手前で先回りの売りが出て、効き目が前倒しになりうる。</li>
</ul></div>

<h2 id="after">続きの検証：空売りが40%を超えた銘柄は、天井の後どれだけ下がったか</h2>
<div class="raw"><b>本人の依頼（原文ママ）</b>：「空売り比率が 40% を超えたことがある銘柄すべてについて、天井を超えた後の1ヶ月後、2ヶ月後、3ヶ月後、半年後の騰落率をそれぞれ表にして、表にじゃないな、折れ線グラフにしてほしい。」</div>
<p class="note"><b>選び方（AIが決めた）</b>：上の23銘柄のうち、上のグラフの7区間（天井の6ヶ月前〜天井後1ヶ月、各20営業日の合計）のどこかで空売り÷出来高が40%を超えた{len(OVER)}銘柄。1日だけなら23銘柄中21銘柄が40%を超えるため、区間の合計で見た。騰落率は天井の日の終値から、20・40・60・120営業日後の終値まで（Yahoo!ファイナンスの分割調整済みの終値、配当は含まない）。縦軸はどのグラフも0〜−80%。点に指を置く（カーソルを当てる）と数字と日付が出る。</p>
<div class="cgrid">{after_charts}</div>
<p class="note">天井から1ヶ月（20営業日）たっていないため線を引けない銘柄：{not_yet}。</p>
<div class="key"><ul>
<li><b>先に注意（AIの判断）</b>：天井は「12/30までで終値が一番高かった日」なので、天井後の騰落率は作り方からして必ずマイナスになる。<b>下げ幅の大きさそのものより、40%を超えた銘柄と超えなかった銘柄の差</b>を見るためのグラフ。</li>
<li><b>1〜2ヶ月後は、40%を超えた銘柄のほうが下げが小さい</b>：中央値は1ヶ月後 {MO[1][0]:+.0f}%（超えなかった銘柄 {MU[1][0]:+.0f}%）、2ヶ月後 {MO[2][0]:+.0f}%（同 {MU[2][0]:+.0f}%）。</li>
<li><b>3ヶ月後・半年後は差がない</b>：3ヶ月後 {MO[3][0]:+.0f}%（同 {MU[3][0]:+.0f}%）、半年後 {MO[4][0]:+.0f}%（同 {MU[4][0]:+.0f}%）。半年後まで測れるのは40%超えが{MO[4][1]}銘柄、超えなかった側が{MU[4][1]}銘柄だけ。</li>
<li><b>空売りが多いから下げが小さい、とは言えない（AIの判断）</b>：40%を超えた側はイオン・オリエンタルランド・リクルート・セイコーグループのような大型で値動きの穏やかな株が多く、超えなかった側はPowerX・テラドローン・キオクシアのような急騰した成長株が多い。差は空売りの多さより、銘柄の性格（大きさ・値動きの荒さ）で説明できてしまう。40%を超えた側でも太陽誘電・メイコーは半年で−66%前後と、超えなかった側と同じくらい崩れている。</li>
<li><b>同じ狙いの人の影響（AIの判断）</b>：「空売りが多い銘柄は買い戻しが入るので天井後も下げにくい」と考えて天井後に買う人が増えれば、その買いが先に入って、この差は縮むか消えうる。9銘柄・1年分なので、年ごとの変化は測れていない。</li>
</ul></div>

<h2>やり方と限界</h2>
<div class="def"><ul>
<li><b>データ</b>：松井証券アプリの銘柄詳細→売買分析→過去情報の「売」の日次（現物売・新規売・返済売・空売り、千株）。2026-12-30〜31にAIがアプリを操作して読み取った。<b>4つの合計が出来高（Yahoo!ファイナンス）と合うか全日で確かめ</b>、合わない日は画面の割合の行と見比べて直した。日ごとの値は <code>docs/data_kensho_aeonfumiage/buckets.json</code>。</li>
<li><b>まだ合っていない日</b>：8銘柄の計11日が出来高と最大1.2%ずれたまま（古河電4/7、セイコーG 5/8・9/15、精工技研5/29、ノースサンド7/23など）。どれも区間20日のうちの1日で、割合への影響は0.1ポイント未満。レゾナックは全日でアプリの合計がYahoo!の出来高より一律1.36%多い。数え方の違いとみられ、比で揃っていることで読み違いがないことを確かめた。</li>
<li><b>天井</b>：上昇トレンド中の終値の最高値の日。天井の日を「1ヶ月前」の最後の日に含め、そこから20営業日ずつさかのぼった。ユビAI・HENNGE・サイバトラスト・ベイカレント・ノースサンドは12/30、HiJoJoは12/29が天井で、まだ高値を更新中のため天井の位置は暫定（※）。PowerX・HiJoJoは上場前の区間がない。</li>
<li><b>起点</b>：天井の前500営業日（約2年）のうち、配当込み調整済み終値（Yahoo!ファイナンス）が一番安かった日。銘柄名の下に「起点 → 天井（その間の上昇率・営業日数）」で書いた。上場から2年たっていない銘柄は上場後の最安値の日。AIメカテックは500営業日の端が最安値なので、本当の起点はもっと前の可能性がある。</li>
<li><b>キオクシア</b>：株式分割（1→3）前に保存した6・7月分は3倍して単位を揃えた。</li>
<li><b>推計であること</b>：アプリの数字は松井証券の実際の約定ではなく、市場全体の出来高を空売り比率・信用の比率で振り分けた推計。空売りにはその日のうちに買い戻す高速取引も含まれ、空売りの残高の積み上がりとは読めない。</li>
<li>以前このタブにあった「約1ヶ月の現物買い越しの比較」は、本人の指示（空売りの割合だけでよい）で外した。もとの集計は git の履歴に残っている。</li>
</ul></div>
<p class="note">2026-12-31掲載、自動更新なし。作成：<code>kensho_aeonfumiage.py</code></p>
</section>
<section id="p-daily" hidden>
<div class="eyebrow">仮説検証 · 2026-12-31</div>
<h1>天井の前後1年、空売りの割合と株価は一緒に動くか</h1>
<p class="sub">長い上昇トレンドのあと下落トレンドに入った銘柄で、天井の前6ヶ月と後6ヶ月（各120営業日）の、毎日の空売り÷出来高と株価を並べた。1枚に1銘柄。</p>
<div class="raw"><b>本人の依頼（原文ママ）</b>：「長い上昇トレンドから下落トレンドに入った銘柄について、上昇トレンド天井の直前3ヶ月と直後半年の1ヶ月間を調べてほしい。まず対象としてはサンリオ、三菱重工、川崎重工、エニーカラー」「任天堂一貫寺。IHI も一貫寺。」「直近6ヶ月と天井後の6ヶ月両方を計測して、それを一つの銘柄だけで、折れ線グラフにして、で、さらに、株価の値動きも重ねて、なんとなく相関がわかるような感じにもしてほしい」</div>
<p class="note">上の段が株価（終値、分割調整済み）、下の段が空売り÷出来高（薄い線が毎日の値、濃い線が20営業日の移動平均＝その日までの20営業日分の平均で、毎日のぶれをならしたもの）。下の段の縦軸は銘柄ごとに20日平均の線が動く範囲に合わせた（銘柄どうしで目盛りが違う）。毎日の値はその範囲を大きくはみ出す日があり、はみ出した分は枠の端で切っている。正確な値はカーソルを当てると出る。2つの段は横軸（日付）をそろえてある。点線の縦線が天井の日。グラフに指を置く（カーソルを当てる）と、その日の株価と空売りの割合が、上下2つの段のあいだに出る。銘柄名を押すと株探のチャート（日足）が開く。縦軸を左右2本にして1枚に重ねなかったのは、目盛りの取り方しだいで関係がないのに連動して見えてしまうため（AIの判断）。</p>
<div class="dlg"><span><i style="border-color:var(--ink)"></i>株価</span><span><i style="border-color:var(--s2);opacity:.4"></i>空売り÷出来高（毎日）</span><span><i style="border-color:var(--s2)"></i>同・20営業日の移動平均</span></div>
{daily_sum}
{daily_cards}
{('<p class="note">読み取り中：' + daily_left + '</p>') if daily_left else ''}
<h2>やり方と限界</h2>
<div class="def"><ul>
<li><b>データ</b>：松井証券アプリの売買分析→過去情報の「売」の日次（現物売・新規売・返済売・空売り）を2026-12-31にAIが画面から読み取った。4つの合計がYahoo!ファイナンスの出来高と合うかを全日で確かめた（6銘柄×240営業日のうち、ずれたのはサンリオの2025-12-10の1日だけで0.004%。ほかは全日一致）。日ごとの値は <code>docs/data_kensho_aeonfumiage/daily6.json</code>。</li>
<li><b>天井</b>：終値（分割調整済み）が一番高かった日。<b>起点</b>は天井の前約2年で配当込み調整済み終値が一番安かった日。</li>
<li><b>推計であること</b>：アプリの数字は市場全体の出来高を空売り比率などで振り分けた推計で、空売りにはその日のうちに買い戻す高速取引も含まれる。空売りの残高とは別物。</li>
<li><b>銘柄の数</b>：6銘柄だけで、どれも本人とAIが「長い上昇のあと下落に入った」と後から選んだもの。天井の日も後から分かったものなので、この形がほかの銘柄にも当てはまるとは言えない。</li>
</ul></div>
<p class="note">2026-12-31掲載、自動更新なし。作成：<code>kensho_aeonfumiage.py</code></p>
</section>
<section id="p-d23" hidden>
<div class="eyebrow">仮説検証 · 2026-12-31</div>
<h1>23銘柄の天井前後1年 — 日ごとの空売りの割合と株価</h1>
<p class="sub">「23銘柄の比較（1ヶ月ずつ）」と同じ23銘柄について、6銘柄のタブと同じ形で、天井の前6ヶ月と後6ヶ月（各120営業日）の毎日の空売り÷出来高と株価を並べた。1枚に1銘柄。</p>
<div class="raw"><b>本人の依頼（原文ママ）</b>：「天井1年ごとパターンについては、最初の、23銘柄の方についても同じようにやってみてほしい。」「6ヶ月経ってないものっていうのはちょこちょこあると思うんだけど、それは、5ヶ月分とかだけ入れて、6ヶ月目が空欄とか、実践が引かれてないような状態になっても問題ない。」</div>
<p class="note">見方は6銘柄のタブと同じ。上の段が株価（終値、分割調整済み）、下の段が空売り÷出来高（薄い線が毎日の値、濃い線が20営業日の移動平均）。下の段の縦軸は銘柄ごとに20日平均の線が動く範囲に合わせた。点線の縦線が天井の日。<b>天井から6ヶ月たっていない銘柄は、12/30までで線が終わり、その先は空けてある</b>。上場前の日も空けてある。グラフに指を置く（カーソルを当てる）と、その日の株価と空売りの割合が上下2つの段のあいだに出る。並び順は「23銘柄の比較」と同じ（今も最高値を更新中→天井から1ヶ月たっていない→天井から1ヶ月以上たって下がっている）。</p>
<div class="dlg"><span><i style="border-color:var(--ink)"></i>株価</span><span><i style="border-color:var(--s2);opacity:.4"></i>空売り÷出来高（毎日）</span><span><i style="border-color:var(--s2)"></i>同・20営業日の移動平均</span></div>
{('<p class="note"><b>読み取り中</b>：空売りの数字をまだ読んでいない日が計' + str(d23_miss) + '日ある（' + d23_missn + '）。その日は株価の線だけで、空売りの線は切れている。</p>') if d23_miss else ''}
{d23_sum}
{d23_cards}
<h2>やり方と限界</h2>
<div class="def"><ul>
<li><b>データ</b>：松井証券アプリの売買分析→過去情報の「売」の日次（現物売・新規売・返済売・空売り）。「23銘柄の比較」で読み取った天井の6ヶ月前〜天井後1ヶ月の分に、天井後2〜6ヶ月の分を2026-12-31に足した。4つの合計がYahoo!ファイナンスの出来高と合うかを全日で確かめた。12-31に足した分はレゾナックを除いて全日一致。レゾナックはアプリの合計がYahoo!の出来高より毎日一律1.36%多く（「23銘柄の比較」と同じ現象）、数え方の違いとみて、空売りの割合はアプリの合計で割っている。日ごとの値は <code>docs/data_kensho_aeonfumiage/daily23.json</code>。</li>
<li><b>銘柄の選び方</b>：23銘柄は本人とAIが「長く上がった」と後から選んだもので、天井の日も後から分かったもの。天井後の比較に使えるのは{len(CMP23)}銘柄で、数が少ない。</li>
<li><b>天井・起点</b>：「23銘柄の比較」と同じ。今も最高値を更新中の銘柄（※）は天井が暫定で、天井の後はまだない。</li>
<li><b>キオクシア</b>：株式分割（1→3）前の分は3倍して単位を揃えた。</li>
<li><b>推計であること</b>：アプリの数字は市場全体の出来高を空売り比率などで振り分けた推計で、空売りにはその日のうちに買い戻す高速取引も含まれる。空売りの残高とは別物。</li>
</ul></div>
<p class="note">2026-12-31掲載、自動更新なし。作成：<code>kensho_aeonfumiage.py</code></p>
</section>
<script>
document.querySelectorAll('.plot').forEach(function (pl) {{
  var d = JSON.parse(pl.dataset.c), svg = pl.querySelector('svg'), tip = pl.querySelector('.tip');
  var NS = 'http://www.w3.org/2000/svg', ring = document.createElementNS(NS, 'circle');
  ring.setAttribute('r', 7); ring.setAttribute('class', 'ring'); ring.style.display = 'none'; svg.appendChild(ring);
  function hide() {{ tip.hidden = true; ring.style.display = 'none'; }}
  function show(ev) {{
    var r = svg.getBoundingClientRect(), sx = (ev.clientX - r.left) / r.width * {GW}, sy = (ev.clientY - r.top) / r.height * {GH};
    var best = null;
    d.ser.forEach(function (s, k) {{
      s.p.forEach(function (q, i) {{
        if (!q || (d.skip0 && i === 0)) return;
        var dist = Math.hypot(q[0] - sx, q[1] - sy);
        if (!best || dist < best.dist) best = {{ dist: dist, k: k, i: i, q: q, s: s }};
      }});
    }});
    if (!best || best.dist > 28) {{ hide(); return; }}
    ring.setAttribute('cx', best.q[0]); ring.setAttribute('cy', best.q[1]);
    ring.setAttribute('stroke', 'var(--s' + (best.k + 1) + ')'); ring.style.display = '';
    var v = best.s.v[best.i];
    tip.innerHTML = '<i style="background:var(--s' + (best.k + 1) + ')"></i><b>' + best.s.n + '</b>　' + d.labs[best.i] + '：<b>' + (d.skip0 && v > 0 ? '+' : '') + v.toFixed(1) + '%</b>' + (best.s.x[best.i] || '');
    tip.hidden = false;
    var px = best.q[0] / {GW} * r.width, py = best.q[1] / {GH} * r.height;
    tip.style.left = ''; tip.style.right = '';
    if (px > r.width / 2) tip.style.right = (r.width - px + 10) + 'px'; else tip.style.left = (px + 10) + 'px';
    tip.style.top = Math.max(0, py - 34) + 'px';
  }}
  svg.addEventListener('pointermove', show); svg.addEventListener('pointerdown', show);
  svg.addEventListener('pointerleave', hide);
}});
</script>
<script>
(function () {{
  var btns = document.querySelectorAll('.pager button');
  function go(p) {{
    btns.forEach(function (b) {{ b.setAttribute('aria-pressed', String(b.dataset.p === p)); }});
    document.getElementById('p-main').hidden = p !== 'main';
    document.getElementById('p-daily').hidden = p !== 'daily';
    document.getElementById('p-d23').hidden = p !== 'd23';
  }}
  btns.forEach(function (b) {{ b.onclick = function () {{ go(b.dataset.p); history.replaceState(null, '', b.dataset.p === 'main' ? location.pathname : '#' + b.dataset.p); }}; }});
  if (location.hash === '#daily') go('daily');
  if (location.hash === '#d23') go('d23');
}})();
document.querySelectorAll('.dplot').forEach(function (pl) {{
  var d = JSON.parse(pl.dataset.c), svg = pl.querySelector('svg'), tip = pl.querySelector('.tip');
  var NS = 'http://www.w3.org/2000/svg', cross = document.createElementNS(NS, 'line');
  cross.setAttribute('class', 'cross'); cross.setAttribute('y1', {PT1}); cross.setAttribute('y2', {PT1 + PH1 + GAP6 + PH2}); cross.style.display = 'none'; svg.appendChild(cross);
  var X = function (i) {{ return {PL6} + i * ({DW} - {PL6} - {PR6}) / (d.n - 1); }};
  function show(ev) {{
    var r = svg.getBoundingClientRect(), sx = (ev.clientX - r.left) / r.width * {DW};
    var i = Math.max(0, Math.min(d.n - 1, Math.round((sx - {PL6}) / (({DW} - {PL6} - {PR6}) / (d.n - 1)))));
    if (d.d[i] == null) {{ tip.hidden = true; cross.style.display = 'none'; return; }}
    cross.setAttribute('x1', X(i)); cross.setAttribute('x2', X(i)); cross.style.display = '';
    var rel = i - d.pk, when = rel === 0 ? '天井の日' : ('天井の' + Math.abs(rel) + '営業日' + (rel < 0 ? '前' : '後'));
    tip.innerHTML = '<b>' + d.d[i] + '</b>（' + when + '）<br>株価 ' + d.p[i].toLocaleString() + '円（天井比 ' + ((d.p[i] / d.p[d.pk] - 1) * 100).toFixed(1) + '%）<br>空売り ' + (d.r[i] == null ? '—' : d.r[i].toFixed(1) + '%') + '（20日平均 ' + (d.m[i] == null ? '—' : d.m[i].toFixed(1) + '%') + '）';
    tip.hidden = false;
    var px = X(i) / {DW} * r.width;
    // 本人の指示 2026-12-31：数字は株価の段と空売りの段のあいだ（境目）に出す
    var mid = ({PT1 + PH1} + {GAP6} / 2) / {DH} * r.height;
    tip.style.left = ''; tip.style.right = ''; tip.style.top = Math.max(0, mid - tip.offsetHeight / 2) + 'px';
    if (px > r.width / 2) tip.style.right = (r.width - px + 10) + 'px'; else tip.style.left = (px + 10) + 'px';
  }}
  svg.addEventListener('pointermove', show); svg.addEventListener('pointerdown', show);
  svg.addEventListener('pointerleave', function () {{ tip.hidden = true; cross.style.display = 'none'; }});
}});
</script>
</div></body></html>'''
OUT.write_text(html, encoding='utf-8')
