"""prices.json と targets.json から results.json（1行1銘柄の損益）を作る。

使い方: python kensho_topixout/analyze.py
条件: 9/1始値で売り、12/15終値で評価。配当（税相当を引いた84.685%）と貸株料（年1.15%）を引く。
"""
import datetime as dt, json, os
H = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(H, 'prices.json')))
T = json.load(open(os.path.join(H, 'targets.json'), encoding='utf-8'))
START, END, FEE, DIVRATE = '2026-09-01', '2026-12-15', 1.15, .84685
# Yahooは3:1分割（11/27）前の配当額90円をそのまま返すので、分割後の30円に直す
P['7921']['div'] = [['2026-11-27', 30.0]]
out = []
for t in T:
    c = t['c']
    if 'open' in t:            # 上場廃止で株価が取れない銘柄は、最後に取れた株価で決済
        o, x, e = t['open'], t['last'], t['last_day']
    else:
        b = {r[0]: r for r in P[c]['b']}
        o, x, e = b[START][1], b[END][2], END
    div = sum(a for d, a in P[c]['div'] if START < d <= e)
    days = (dt.date.fromisoformat(e) - dt.date.fromisoformat(START)).days + 1
    g, d, f = (1 - x / o) * 100, div / o * 100, FEE * days / 365
    out.append(dict(c=c, n=t['n'], o=round(o, 2), x=round(x, 2), e=e, g=g, d=d, f=f, net=g - d * DIVRATE - f))
out.sort(key=lambda r: -r['net'])
json.dump(out, open(os.path.join(H, 'results.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(out))
