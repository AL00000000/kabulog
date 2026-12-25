# -*- coding: utf-8 -*-
"""build_page.py の「07 D-1：新高値の中から「お宝」を選ぶ」の節を作る（2026-12-26追加）。
数値は d1_data.json（newhigh/d1_export.py の出力）。条件を変えた表・大きさ別の表は検証時の値を手で写したもの。"""
import statistics as stt


def _mc(v):
    if v is None:
        return '不明'
    return f'{v / 1e4:.1f}兆' if v >= 1e4 else f'{v:,}億'


def _short(s, n):
    return s if len(s) <= n else s[:n - 1] + '…'


def _d(s):
    return s[5:].replace('-', '/')


def d1_section(rows, D1, last, table, pct, pt, summary):
    sd = summary('d1', 'd1_t')
    x10 = sum(r['d1'] - r['d1_t'] for r in rows if r['y'] < 2020) / 10 * 100
    x20 = sum(r['d1'] - r['d1_t'] for r in rows if r['y'] >= 2020) / 6 * 100
    xn = sum(r['d1'] - r['d1_n'] for r in rows) / len(rows) * 100

    yt = '<div class="scroll"><table><thead><tr><th>年</th><th>D-1</th><th>TOPIX</th><th>日経平均</th><th>対TOPIX（pt）</th></tr></thead><tbody>'
    for r in D1['years']:
        lab = f"{r['y']}年"
        if r['y'] == 2026:
            lab += '<br><span class="small">12月25日まで（年の途中）</span>'
        yt += f"<tr><td>{lab}</td><td class=\"n\">{pct(r['d'])}</td><td class=\"n\">{pct(r['t'])}</td><td class=\"n\">{pct(r['n'])}</td>{pt(r['d'] - r['t'])}</tr>"
    yt += '</tbody></table></div>'

    tr = D1['trades']
    win = sum(t['ex'] > 0 for t in tr) / len(tr) * 100
    med = stt.median(t['ret'] for t in tr) * 100

    def trow(t):
        tv = '不明' if t['t20'] is None else f"{t['t20']:,.0f}億"
        cls = 'pos' if t['ret'] > 0 else 'neg'
        return (f"<tr><td title=\"{t['name']}（{t['code']}）\">{_short(t['name'], 9)}</td><td class=\"n\">{t['buy'][2:].replace('-', '/')}</td>"
                f"<td class=\"n\">{_mc(t['mcap'])}</td><td class=\"n\">{tv}</td><td class=\"n {cls}\">{t['ret'] * 100:+.0f}%</td></tr>")
    th = ('<div class="scroll"><table><thead><tr><th>銘柄</th><th>買った日</th><th title="買った日の推計">時価総額</th>'
          '<th title="買った日までの20営業日の平均">売買代金<br><span style="font-weight:400">20日平均</span></th><th>120日の損益</th></tr></thead><tbody>')
    best = sorted(tr, key=lambda t: -t['ret'])[:8]
    worst = sorted(tr, key=lambda t: t['ret'])[:5]
    bt_ = '<h3>よく効いた回</h3>' + th + ''.join(trow(t) for t in best) + '</tbody></table></div>'
    wt_ = '<h3>大きく外れた回</h3>' + th + ''.join(trow(t) for t in worst) + '</tbody></table></div>'

    nt = ('<div class="scroll"><table><thead><tr><th>銘柄</th><th title="最初のシグナル日（2026年）。最後のシグナル日は銘柄名にカーソル">シグナル</th>'
          '<th title="時価総額は最後のシグナル日の推計、売買代金はその日までの20営業日の平均">時価総額<br><span style="font-weight:400">売買代金20日</span></th>'
          '<th title="直近の通期の営業増益率と、PER">増益<br><span style="font-weight:400">PER</span></th><th title="最初のシグナル日の終値から最終日の終値まで">その後</th></tr></thead><tbody>')
    for t in D1['now']:
        sg = _d(t['first'])
        og = '大幅' if t['og0'] > 5 else f"+{t['og0'] * 100:.0f}%"
        per = '—' if t['per'] is None else f"{t['per']:.0f}倍"
        cls = 'pos' if t['since'] > 0 else 'neg'
        tip = f"{t['name']}（{t['code']}・{t['sec']}）。シグナル{t['n']}回（{_d(t['first'])}〜{_d(t['last'])}）、業種の新高値の割合 {t['ss'] * 100:.0f}%"
        nt += (f"<tr><td title=\"{tip}\">{_short(t['name'], 8)}</td><td class=\"n\">{sg}</td><td class=\"n\">{_mc(t['mcap'])}<br>{t['t20']:,.1f}億</td>"
               f"<td class=\"n\">{og}<br>{per}</td><td class=\"n {cls}\">{t['since'] * 100:+.0f}%</td></tr>")
    nt += '</tbody></table></div>'

    full = D1['full'] * 100
    tpx = (last['TOPIX'] - 1) * 100
    nk = (last['N225'] - 1) * 100
    return f'''<section>
<h2><span class="n">07</span>D-1：新高値の中から「お宝」を選ぶ（大型株）</h2>
<blockquote class="req">本人の言葉（原文ママ）：「新高値になったやつだけを買っても、大半はゴミだという結果がバックテストからは明らかになったので、これらの中からどのようにしたら当時からお宝を選別できたかっていうのをあらゆる方向性から考えて試行錯誤してください。」</blockquote>
<p class="lead">新高値を全部買うと、大型株でも16起点の平均−8.3pt（対TOPIX）で負ける。そこに<b>「同じ業種の1/3超も新高値」</b>と<b>「直近の通期で営業増益20%超」</b>を足すと、16起点の平均<b>{sd[0]:+.1f}pt</b>（{sd[1]}/16勝、最悪{sd[2]:+.1f}pt、2010年代{x10:+.1f}pt・2020年代{x20:+.1f}pt、対日経{xn:+.1f}pt）。2010年1月から{D1['last']}までの通しは<b>{full:+,.0f}%</b>（TOPIX {tpx:+.0f}%、日経 {nk:+.0f}%）、最大の下落{D1['mdd'] * 100:.0f}%（TOPIX {D1['tmdd'] * 100:.0f}%）。ルールは上のD-1の「詳しいルール」。</p>
<div class="rule"><ul>
<li><strong>お宝を当てるルールではない</strong>：お宝（買ってから1年以内に2倍）が混ざる割合を大型株で約5%→約10%に上げ、ゴミ（1年後に対TOPIX−30%以下）は同じか少し減らす。売買{len(tr)}回のうちTOPIXに勝ったのは{win:.0f}%、1回の損益の中央値は{med:+.1f}%。</li>
<li><strong>少数の大当たり頼み</strong>：後知恵で、通しの超過益の上位10銘柄（三井金属・JX金属・フジクラ・日本郵船・SCREEN・古河電工・レーザーテック・チェンジ・住友電工・大成建設）を除くと+11.7pt（2020年代は+4.1pt）、上位20銘柄を除くと+8.7pt。</li>
<li><strong>中小型株（1000億円未満）では効かない</strong>：同じ条件で300〜1000億円は+1.5pt（5/16勝）、300億円未満は−8.9pt（3/16勝）。</li>
<li><strong>業種の天井でつかむ危険</strong>：業種ごと動いている時に乗るので、業種の天井で買うことがある。2026年7月初めの電子部品（イビデン・太陽誘電など）や2026年6月のキオクシアがその形。</li>
</ul></div>
<h3>起点ごとの成績（各年の最初の営業日から2年）</h3>
{table('d1', 'd1_t', 'd1_mdd')}
<h3>年ごとの成績（2010年1月4日から通しで運用）</h3>
{yt}
<details class="more"><summary>条件を変えたときの成績（16起点の平均、対TOPIX）</summary>
<div class="scroll"><table><thead><tr><th>変えたところ</th><th>平均（pt）</th><th>勝ち</th></tr></thead><tbody>
<tr><td>新高値すべて（大型株、条件なし）</td><td class="n neg">−8.3</td><td class="n"></td></tr>
<tr><td>業種の条件だけ／増益の条件だけ</td><td class="n pos">+7.9／+3.5</td><td class="n"></td></tr>
<tr><td title="同じ日に複数あるときの順番をランダムにした3通り">買う順番をランダムに</td><td class="n pos">+20.2〜+20.7</td><td class="n">15〜16/16</td></tr>
<tr><td>1銘柄5%／7%／15%／20%</td><td class="n pos">+14.3／+18.8／+25.3／+22.4</td><td class="n"></td></tr>
<tr><td title="250日は最悪の起点が−38.9pt">保有60／90／180／250日</td><td class="n pos">+14.1／+12.3／+12.8／+18.5</td><td class="n"></td></tr>
<tr><td>損切り−20%／保有中の高値から−25%で売る</td><td class="n pos">+18.9／+14.5</td><td class="n"></td></tr>
<tr><td>PER30倍未満を足す</td><td class="n pos">+21.3</td><td class="n">15/16</td></tr>
<tr><td>TOPIXが200日線より上の日だけ買う</td><td class="n pos">+17.7</td><td class="n">15/16</td></tr>
<tr><td>上場来高値だけ（52週高値は除く）</td><td class="n pos">+14.0</td><td class="n"></td></tr>
<tr><td>時価総額1000〜3000億／3000億以上／1兆以上</td><td class="n pos">+15.1／+12.9／+3.7</td><td class="n"></td></tr>
<tr><td>空いたお金をTOPIXでなく現金</td><td class="n pos">+16.6</td><td class="n"></td></tr>
<tr><td title="業種の割合・増益率・保有日数などの線を変えた162通り">条件の線を162通り変える</td><td class="n pos">大型株は全部プラス</td><td class="n"></td></tr>
</tbody></table></div>
<p class="small">検証した時点の値（株数の推計を直す前後で±1pt程度ずれる）。足しても良くならない条件が多く、これ以上条件を足すのは当てはめすぎになると判断した。</p>
</details>
<details class="more"><summary>大きさ別：1回ごとのお宝率・ゴミ率（2010〜2025年）</summary>
<p class="tl-n">60営業日ぶり以上の新高値（20日平均売買代金1億円以上）。お宝＝1年以内に終値で2倍、ゴミ＝1年後に対TOPIX−30%以下。2026年の新高値は1年後の結果が出ていないので入れていない。</p>
<div class="scroll"><table><thead><tr><th>時価総額</th><th title="D-1＝業種の1/3超が新高値・営業増益20%超。カーソルで回数">条件</th><th>お宝</th><th>ゴミ</th><th title="1年後の対TOPIXの中央値／平均">1年後<br><span style="font-weight:400">中央／平均</span></th></tr></thead><tbody>
<tr><td>〜300億</td><td title="2,168回">すべて</td><td class="n">19.6%</td><td class="n">41.8%</td><td class="n">−22／−6%</td></tr>
<tr><td>〜300億</td><td title="242回">D-1</td><td class="n">17.4%</td><td class="n">31.8%</td><td class="n">−15／0%</td></tr>
<tr><td>300〜1000億</td><td title="3,546回">すべて</td><td class="n">9.6%</td><td class="n">17.8%</td><td class="n">−5／+2%</td></tr>
<tr><td>300〜1000億</td><td title="469回">D-1</td><td class="n">11.3%</td><td class="n">19.0%</td><td class="n">−4／+4%</td></tr>
<tr><td>1000〜3000億</td><td title="3,389回">すべて</td><td class="n">6.0%</td><td class="n">14.5%</td><td class="n">−5／0%</td></tr>
<tr><td>1000〜3000億</td><td title="345回">D-1</td><td class="n pos">11.9%</td><td class="n">13.3%</td><td class="n">+3／+7%</td></tr>
<tr><td>3000億〜1兆</td><td title="2,145回">すべて</td><td class="n">4.8%</td><td class="n">14.3%</td><td class="n">−5／0%</td></tr>
<tr><td>3000億〜1兆</td><td title="220回">D-1</td><td class="n pos">9.5%</td><td class="n">11.4%</td><td class="n">−2／+12%</td></tr>
<tr><td>1兆〜</td><td title="1,467回">すべて</td><td class="n">4.0%</td><td class="n">10.1%</td><td class="n">−2／+2%</td></tr>
<tr><td>1兆〜</td><td title="143回">D-1</td><td class="n pos">10.5%</td><td class="n">9.1%</td><td class="n">0／+13%</td></tr>
</tbody></table></div></details>
<details class="more"><summary>よく効いた回・大きく外れた回</summary>
<p class="tl-n">時価総額は株価×その期の株数の推計（買った日）。キオクシアは株数か株価の扱いが合っていない可能性が高く、時価総額・売買代金は信用できない。</p>
{bt_}{wt_}</details>
<details class="more"><summary>例に挙がった銘柄は取れたか</summary><ul>
<li><b>フジクラ</b>：3回とらえた（2023年6月は最初の新高値から7日後、2024年2月は当日、2025年6月は18日後）。</li>
<li><b>キオクシア（2025年）</b>：取れない。上場直後で通期の業績がない。</li>
<li><b>太陽誘電（2025年9月）</b>：取れない。営業増益+15%で条件に届かず、PERも175倍。</li>
<li>大型株のお宝288回のうち、2倍になる前にD-1のシグナルが出たのは45%（ゴミは17%、それ以外は24%）。最初の新高値から中央値18日後。</li>
<li>時価総額300億円以上のお宝841回を分けると、赤字・減益・テーマ型が41%、「増益で低PER」型は14%。業績で選べるのはお宝の一部だけ。</li>
</ul></details>
<details class="more"><summary>今（{D1['last']}）当てはまっている銘柄（直近120営業日にシグナル、{len(D1['now'])}銘柄）</summary>
<p class="tl-n">時価総額の大きい順。機械的に抜き出しただけで、推奨ではない。「その後」は最初のシグナル日の終値から{D1['last']}の終値まで。銘柄名にカーソルを当てると証券コード・業種が出る。</p>
{nt}</details>
<details class="more"><summary>効かなかった選び方と、中小型株の候補</summary><ul>
<li><b>値動きだけで選ぶ</b>（直近の上昇率・ボラ・移動平均、機械学習を含む）：2倍株の確率は上がる（上位20%で約20%、下位は2〜4%）が、外れも大きくなり平均はほぼ増えない。</li>
<li><b>買った後に強かった株に乗る・買い増す</b>：最初の20日・60日に強くても、その後の平均は対TOPIXほぼ0。</li>
<li><b>後知恵で次の期の大幅増益を知っていても</b>、1年後の対TOPIXの中央値は−1〜−5%。業績を当ててもお宝は半々。</li>
<li><b>中小型株の候補</b>（1000億円未満）：決算期の商いが一番膨らんだ日（決算期末の20〜58日後、その日までの情報で判定）の2日間で対TOPIX+3%超、PER0〜30倍、上場来高値、60日で売る：+32.7pt（13/16勝）。ただし2010年代+43pt・2020年代+15pt、300億円未満だけでは8/16勝。上場廃止株が入っていない影響も中小型ほど大きく、D-1より信頼度は低い。</li>
</ul></details>
<p class="small">業績はIRBANKの今の表示を、決算期末から60日後に分かったものとして使った（後から直された数値が混ざる可能性あり）。上場廃止した銘柄は入っていない。数千通りの条件の中から選んだので、今後はこれより弱く出ると見るべき。2026年は12月25日までの途中の年。スクリプトは <code>kensho_backtest/newhigh/</code>。</p>
</section>'''
