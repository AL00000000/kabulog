"""docs/kensho_buyback.html を作る。元データは C:/Users/yt/buyback-study（analyze.py → extra.py のあと）。自動更新なし。"""
import json, html
from pathlib import Path

R = Path(__file__).resolve().parent.parent
SRC = Path('C:/Users/yt/buyback-study')
U = json.load(open(R / 'kensho_size/data/universe.json', encoding='utf8'))
S = json.load(open(SRC / 'summary.json', encoding='utf8'))
X = json.load(open(SRC / 'extra.json', encoding='utf8'))
EV = json.load(open(SRC / 'events.json', encoding='utf8'))
CSS = (R / 'kensho_buyback/base.css').read_text(encoding='utf8')


def p(v, d=1, sign=True):
    if v is None:
        return '<span class="no">—</span>'
    c = 'pos' if v > 0 else 'neg' if v < 0 else ''
    return f'<span class="num {c}">{v:+.{d}f}%</span>' if sign else f'<span class="num">{v:.{d}f}%</span>'


def m(s, k='mean'):
    return p(s.get(k)) if s.get('n') else '<span class="no">—</span>'


def up(s):
    return f'<span class="num">{s["up"]:.0f}%</span>' if s.get('n') else '—'


def n(s):
    return f'<span class="num">{s.get("n", 0):,}</span>'


def oku(x):
    v = x / 1e8
    return f'{v:,.0f}' if v >= 10 else f'{v:,.1f}' if v >= 1 else f'{v:.2f}'


T = S['table']
h = []
h.append('<h2>① 発表 → 1か月の騰落率</h2>')
h.append('<table><thead><tr><th class="l">時価総額比</th><th>件数</th><th>平均</th><th>中央値</th><th>上がった<br>割合</th><th>TOPIX差<br>平均</th><th class="c">発表前5日<br>TOPIX差</th></tr></thead><tbody>')
for r in T:
    h.append(f'<tr><td class="l">{r["band"]}</td><td>{n(r["m1"])}</td><td>{m(r["m1"])}</td><td>{m(r["m1"], "med")}</td><td>{up(r["m1"])}</td><td>{m(r["m1x"])}</td><td class="c">{m(r["pre5x"])}</td></tr>')
h.append('</tbody></table><p class="note">20%を超える帯は3〜6件しかなく、傾向とは言えない。発表前5日のTOPIX差はどの帯も±1.6%以内で、先回りの買いの跡は見えない。</p>')

h.append('<h2>② 取得開始から5営業日の騰落率</h2>')
h.append('<table><thead><tr><th class="l">時価総額比</th><th>件数</th><th>平均</th><th>TOPIX差</th><th>翌営業日開始<br>を除く件数</th><th>同 平均</th><th>同 TOPIX差</th></tr></thead><tbody>')
for r in T:
    h.append(f'<tr><td class="l">{r["band"]}</td><td>{n(r["s5"])}</td><td>{m(r["s5"])}</td><td>{m(r["s5x"])}</td><td>{n(r["s5_late"])}</td><td>{m(r["s5_late"])}</td><td>{m(r["s5x_late"])}</td></tr>')
h.append('</tbody></table><p class="note">取得は発表の翌営業日に始まることが多く、その場合は発表への反応がそのまま入る。それを除くと10%以上まとめて55件で TOPIX差 +1.6%（t=1.3、偶然の範囲）。</p>')

h.append('<h2>③ 取得期間中の四半期末（自粛入り）→ 5営業日後</h2>')
h.append('<table><thead><tr><th class="l">時価総額比</th><th>四半期末<br>の数</th><th>平均</th><th>上がった<br>割合</th><th>TOPIX差</th><th class="c">前5日<br>平均</th><th>前5日<br>TOPIX差</th></tr></thead><tbody>')
for r in T:
    h.append(f'<tr><td class="l">{r["band"]}</td><td>{n(r["q"])}</td><td>{m(r["q"])}</td><td>{up(r["q"])}</td><td>{m(r["qx"])}</td><td class="c">{m(r["qpre"])}</td><td>{m(r["qprex"])}</td></tr>')
h.append('</tbody></table>')
h.append('<p class="sub" style="margin-top:14px">同じ決算月の全銘柄の平均（同じ5日間・上下1%を除く単純平均）との差。配当の権利落ちが入る期末・中間と、入らない第1・第3四半期末に分けた。</p>')
h.append('<table><thead><tr><th class="l">時価総額比</th><th>数</th><th>前5日</th><th>後5日</th><th>配当なし<br>前5日</th><th>配当なし<br>後5日</th><th class="c">配当あり<br>前5日</th><th class="c">配当あり<br>後5日</th></tr></thead><tbody>')
for r in X:
    t = lambda s: f'{m(s)}<small> t={s["t"]:.1f}</small>' if s.get('n', 0) > 1 else '—'
    h.append(f'<tr><td class="l">{r["band"]}</td><td>{n(r["pre"])}</td><td>{t(r["pre"])}</td><td>{t(r["post"])}</td><td>{t(r["pre_nodiv"])}</td><td>{t(r["post_nodiv"])}</td><td class="c">{t(r["pre_div"])}</td><td class="c">{t(r["post_div"])}</td></tr>')
h.append('</tbody></table><p class="note">同じ取得枠の四半期どうしは日付が重なるので、t値は実際より強めに出ている。</p>')

h.append('<h2>年ごと（10%以上をまとめたもの）</h2>')
h.append('<table><thead><tr><th class="l">発表の年</th><th>件数</th><th>1か月<br>平均</th><th>1か月<br>TOPIX差</th><th class="c">発表前5日<br>TOPIX差</th><th>開始5日<br>平均</th><th>四半期末<br>の数</th><th>四半期末後<br>5日 TOPIX差</th></tr></thead><tbody>')
for r in S['byyear']:
    h.append(f'<tr><td class="l">{r["year"]}</td><td>{n(r)}</td><td>{m(r["m1"])}</td><td>{m(r["m1x"])}</td><td class="c">{m(r["pre5x"])}</td><td>{m(r["s5"])}</td><td>{n(r["q"])}</td><td>{m(r["qx"])}</td></tr>')
h.append('</tbody></table><p class="note">2026年の1か月は11月半ばまでの発表分。2017年は10%以上が1件だけ（開示が集まりにくい年なのか、元々少ないのかは未確認）。</p>')

big = sorted([e for e in EV if e['ratio'] >= 10], key=lambda e: e['ann'], reverse=True)
h.append(f'<h2>10%以上の一覧（{len(big)}件・新しい順）</h2>')
h.append('<table id="ls"><thead><tr><th class="l" style="width:76px">発表日</th><th class="l">銘柄</th><th style="width:9%">比率</th><th style="width:11%" title="発表直前の時価総額">時価総額<br>(億円)</th><th style="width:10%" title="発表直前の20営業日平均">売買代金<br>(億円)</th><th style="width:11%">1か月</th><th style="width:11%">開始5日</th><th class="c" style="width:11%" title="取得期間中の各四半期末→5営業日後の平均">四半期末<br>後5日</th></tr></thead><tbody>')
for e in big:
    nm = U.get(e['code'], {}).get('name', e['code'])
    qs = [q['r'] for q in e['quarters']]
    qt = ' '.join(f"{q['q'][:7]}:{q['r']:+.1f}%" for q in e['quarters'])
    tip = html.escape(f"{nm}（{e['code']}）取得枠{oku(e['amount'])}億円 期間{e['start']}〜{e['end']} 発表{e['time']}")
    h.append(f'<tr><td class="l num">{e["ann"][2:].replace("-", "/")}</td><td class="l" title="{tip}"><a href="https://kabutan.jp/stock/?code={e["code"]}" target="_blank" rel="noopener">{html.escape(nm)}</a></td>'
             f'<td class="num">{e["ratio"]:.1f}%</td><td class="num">{oku(e["mcap"])}</td><td class="num">{oku(e["tv20"])}</td><td>{p(e.get("m1"))}</td><td>{p(e.get("s5"))}</td>'
             f'<td class="c" title="{qt}">{p(sum(qs) / len(qs)) if qs else "—"}</td></tr>')
h.append('</tbody></table>')

DEF = '''<div class="def"><ul>
<li><b>本人が決めた定義</b>：比率＝取得上限の<b>金額</b>÷発表直前の時価総額／市場で数か月かけて買う<b>通常型だけ</b>（ToSTNeT・自己株TOB・特定株主から・取得期間14日未満は除く）／自粛＝取得期間中の四半期末の終値→5営業日後の終値／2017年〜2026-12-16</li>
<li><b>AIが決めたこと</b>：起点は取引時間の後の開示ならその日の終値、取引時間中・寄り前なら前日の終値／1か月＝起点の1か月後の同じ日付までの最後の終値／開始5日＝開始日の前日終値→開始日を1日目とする5営業日目／TOPIX差＝1306（TOPIX連動ETF）を引いた値／株価は分割調整あり・配当調整なし</li>
<li><b>データ</b>：IRBANKの適時開示から自社株買い決定7,450件のPDFを読み、使えたのは通常型5,303件。<b>上場廃止の461件は株価が無く入っていない</b>（MBO等で消えた会社が抜けた、生き残りの偏りあり）。金額・期間が読めない544件、株式数が読めない78件も除外</li>
</ul></div>'''

KEY = '''<div class="key"><ul>
<li>比率が大きいほど<b>発表→1か月</b>は上がる。10〜15%は平均+14.8%（TOPIX差+14.1%・80件）、15〜20%は+20.2%（18件）。20%超は件数が少なく傾向とは言えない</li>
<li><b>取得開始5日</b>の上昇は大半が発表への反応。翌営業日開始を除くと偶然の範囲</li>
<li><b>自粛に入った後（四半期末→5日）は下がらず、むしろ上がる</b>。弱いのは四半期末の<b>前</b>5日。配当の権利落ちの無い第1・第3四半期末でも同じで、同じ決算月の全銘柄平均と比べても比率が大きいほど差が広がる（10%以上：前−0.9%、後+1.5%）。理由（自粛直前に買いが減る・決算前の手仕舞いなど）は推測で、確かめていない</li>
</ul></div>'''

page = f'''<!doctype html>
<html lang="ja" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>大きな自社株買いは上がるか</title><style>{CSS}
#ls{{table-layout:fixed}} #ls a{{color:inherit}} #ls td{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}} .no{{color:var(--ink-3)}}
@media (max-width:600px){{#ls{{font-size:10.5px}} #ls th{{font-size:9px}} #ls th,#ls td{{padding:3px 2px}} #ls th:nth-child(1){{width:52px!important}} #ls .num{{letter-spacing:-.03em}}}}
</style></head><body><div class="wrap">
<div class="eyebrow">仮説検証 · 2026-12-28</div><h1>大きな自社株買いは上がるか</h1>
<p class="sub">取得枠が時価総額の10%以上の自社株買いを5%刻みで分け、<b>発表→1か月</b>・<b>取得開始→5営業日</b>・<b>四半期末（自粛入り）→5営業日</b>の騰落率を見た。5%未満と5〜10%は比べるための参考。</p>
{KEY}{DEF}
{''.join(h)}
</div></body></html>'''
(R / 'docs/kensho_buyback.html').write_text(page, encoding='utf8')
print('ok', len(page))
