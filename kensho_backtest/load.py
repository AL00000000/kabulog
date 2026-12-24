# 日足JSONを行列(日付×銘柄)にまとめて pickle 化する
import json, os, glob, pickle, numpy as np, pandas as pd
D = os.environ.get('BT_DATA', '/tmp/claude-0/s/055070867326/scratchpad/ath/data')
rows = {}
for p in glob.glob(f'{D}/yahoo/*.json'):
    code = os.path.basename(p)[:-5]
    d = json.load(open(p))
    if (d['meta'].get('instrumentType') or '') != 'EQUITY' and code != '1306':
        continue
    idx = pd.to_datetime(np.array(d['t']) + 9 * 3600, unit='s').normalize()
    df = pd.DataFrame({k: d[k] for k in 'ohlcv'}, index=idx, dtype=float)
    df = df[~df.index.duplicated(keep='last')]
    # 1日だけ飛んで翌日戻る値(データの誤り)を消す
    c = df['c']; r1 = c / c.shift(1); r2 = c.shift(-1) / c
    bad = ((r1 < 0.4) & (r2 > 2.0)) | ((r1 > 2.5) & (r2 < 0.5))
    df.loc[bad, :] = np.nan
    rows[code] = df
fields = {}
cal = rows['1306'].index
cal = cal[cal >= '2000-01-01']
for f in 'ohlcv':
    fields[f] = pd.DataFrame({c: df[f] for c, df in rows.items()}).reindex(cal)
n = json.load(open(f'{D}/n225.json'))['chart']['result'][0]
n225 = pd.Series(n['indicators']['quote'][0]['close'],
                 index=pd.to_datetime(np.array(n['timestamp']) + 9 * 3600, unit='s').normalize())
n225 = n225[~n225.index.duplicated(keep='last')].reindex(cal).ffill()
pickle.dump({'f': fields, 'n225': n225}, open(f'{D}/mat.pkl', 'wb'))
print(len(rows), fields['c'].shape)
