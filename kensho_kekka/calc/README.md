# 再計算用のコード（結果論ベースの7案）

決算の4案・C-2＋決算・ネットキャッシュ2案の計算に使ったコードを、作業用の場所からそのまま写したもの。

- `../plan_earn.py`：決算の4案と C-2＋決算を走らせ、`docs/data_kenshokekka/data.json` の年ごとの騰落率と一致するか確かめてから `docs/data_kenshoplan/<案>.json` を書く。
- `../plan_nc.py`：ネットキャッシュの2案（NC08・NC06S）を同じように書き出す。値段は rk.py と同じく、1日で5倍を超える誤った値動き（3676・2997の2026年12月など）を0にしたものを使う。
- `bc.py`・`bt.py`・`rk.py`：計算の本体。`../../kensho_backtest/` のものに、決算で買った分（sig2）、次の決算の前日に売る（EXITMASK）、毎日の保有割合（POSW）を足した版。
- `earn_unbiased.py` ← `earn_size.py` ← `earn_bt_all.py`／`earn_bt.py`：決算の合図（本決算でTOPIXより+5%以上）。
- `nc_gen_bt.py` ← `ideas1.py`・`common.py`：ネットキャッシュの銘柄選び。
- 元データを作るコード：`earn_events_all.py`（IRBANKの開示一覧 → 決算の反応日）、`fund_build.py` → `value_mats2.py`（EDINETの有価証券報告書 → ネットキャッシュ・時価総額・ROE）。

コードの中の読み書き先は作業用の場所（`/tmp/claude-0/s/.../ath/data`）のまま。株価（Yahoo、約0.7GB）とEDINETから作った表（約1.1GB）は大きいので、リポジトリには入れていない。EDINETのAPIキーはコードに書いていない（通信の途中で付ける形）。
