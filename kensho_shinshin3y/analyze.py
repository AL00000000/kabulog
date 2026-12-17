# 新新高値(6か月以上)→ぴったり3年後(休場なら以降の最初の営業日)の終値。起点=前回の上場来高値。年=新新高値の年。本人の指定 2026-12-17
import json, sys, statistics as st, datetime as dt, urllib.request, time, bisect
sys.path.insert(0, '.')
import build_shinshin as b
d = json.load(open('docs/data_shinshin/data.json', encoding='utf-8'))
u = "https://query1.finance.yahoo.com/v8/finance/chart/1306.T?period1=1230768000&period2=%d&interval=1d" % int(time.time())
r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': b.UA}), timeout=30))['chart']['result'][0]
tp = [(time.strftime('%Y-%m-%d', time.gmtime(t + 9 * 3600)), c) for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c]
# 1306 は Yahoo が受益権の分割を調整していない(前日比で1/10等に飛ぶ)。5倍以上の飛びは分割とみて過去側を割り戻す
for i in range(len(tp) - 1, 0, -1):
    r_ = tp[i][1] / tp[i - 1][1]
    if r_ < 0.2 or r_ > 5:
        k_ = round(1 / r_) if r_ < 1 else 1 / round(r_)
        print('1306 分割補正', tp[i][0], k_)
        tp[:i] = [(dd, c / k_) for dd, c in tp[:i]]
tpd = [x[0] for x in tp]
def plus3(day):
    y, m, dd = map(int, day.split('-'))
    try: return dt.date(y + 3, m, dd).isoformat()
    except ValueError: return dt.date(y + 3, 3, 1).isoformat()   # 2/29 → 3/1
def first_on_or_after(dates, t):
    i = bisect.bisect_left(dates, t); return i if i < len(dates) else None
out = []; skip = []
for day in sorted(d['days']):
    for row in d['days'][day]['rows']:
        if row.get('tier') != 6: continue
        t = plus3(day)
        if t > '2026-12-17': continue
        bars = b.bars_of(row['code']); bd = [x[0] for x in bars]
        i = first_on_or_after(bd, t); j = b.judge(row['code'], day)
        if i is None or not j: skip.append((day, row['code'], row['name'], 'no bar' if i is None else 'judge')); continue
        if bd[i] > (dt.date.fromisoformat(t) + dt.timedelta(days=10)).isoformat(): skip.append((day, row['code'], row['name'], '3年後付近に足なし ' + bd[i])); continue
        k0 = first_on_or_after(tpd, day); k1 = first_on_or_after(tpd, t)
        topix = (tp[k1][1] / tp[k0][1] - 1) * 100 if k0 is not None and k1 is not None and tpd[k0] == day else None
        out.append({'year': day[:4], 'day': day, 'code': row['code'], 'name': row['name'], 'base': j[0], 'end_day': bd[i], 'end': bars[i][2],
                    'ret': (bars[i][2] / j[0] - 1) * 100, 'topix': topix})
json.dump({'rows': out, 'skip': skip}, open('kensho_shinshin3y/results.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('年|件数|単純平均|中央値|プラス割合|TOPIX単純平均|TOPIX中央値|超過(平均)|超過(中央値)')
def line(lab, R):
    v = [x['ret'] for x in R]; tv = [x['topix'] for x in R if x['topix'] is not None]; ex = [x['ret'] - x['topix'] for x in R if x['topix'] is not None]
    print(lab, len(v), f"{st.mean(v):+.1f}", f"{st.median(v):+.1f}", f"{sum(x>0 for x in v)/len(v)*100:.0f}%", f"{st.mean(tv):+.1f}" if tv else '-', f"{st.median(tv):+.1f}" if tv else '-', f"{st.mean(ex):+.1f}" if ex else '-', f"{st.median(ex):+.1f}" if ex else '-', sep='|')
for y in sorted({x['year'] for x in out}): line(y, [x for x in out if x['year'] == y])
line('全体', out)
print('除外', len(skip), skip[:10]); print('TOPIXなし', sum(x['topix'] is None for x in out))
