# -*- coding: utf-8 -*-
"""株探の週足ページ(信用残つき)から、各イベント前の信用買い残を取る。
対象: いずれかのイベント時点で概算時価総額1300億円未満の銘柄（2026-12-24に500億円未満から広げた）。
出力: data/margin/{code}.json = [[週末日, 終値, 売買高, 売り残, 買い残], ...]
403/429 が続いたら止める(無理に取りに行かない)。
"""
import concurrent.futures as cf
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "margin"
OUT.mkdir(parents=True, exist_ok=True)
P = pd.read_pickle(HERE / "data" / "panel.pkl")
PAGES = (1, 2, 4, 6)  # 1=直近, 2=2025年12月, 4=2024年12月, 6=2023年12月
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
stop = threading.Event()
bad = [0]
ROW = re.compile(r'<tr[^>]*>(.*?)</tr>', re.S)
DAY = re.compile(r'(\d\d)/(\d\d)/(\d\d)')


def num(s):
    s = re.sub(r"[,\s]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def page(code, n):
    url = f"https://kabutan.jp/stock/kabuka?code={code}&margin_balances=1&ashi=wek&page={n}"
    for k in range(3):
        if stop.is_set():
            return None
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                h = r.read().decode("utf8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503):
                bad[0] += 1
                if bad[0] > 15:
                    stop.set()
                time.sleep(20)
            else:
                return []
        except Exception:
            time.sleep(4)
    else:
        return None
    rows = []
    for t in re.findall(r'<table class="stock_kabuka[^>]*>(.*?)</table>', h, re.S):
        if "買い残" not in t:
            continue
        for tr in ROW.findall(t):
            c = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            m = DAY.match(c[0]) if c else None
            if m and len(c) >= 7:
                # 日付 終値 前週比率 売買単価 売買高 売り残 買い残 信用倍率
                rows.append(["20%s-%s-%s" % m.groups(), num(c[1]), num(c[4]), num(c[5]), num(c[6])])
    time.sleep(0.3)
    return rows


def job(code):
    p = OUT / f"{code}.json"
    if p.exists() or stop.is_set():
        return
    rows = []
    for n in PAGES:
        r = page(code, n)
        if r is None:
            return
        rows += r
        if not r:
            break
    p.write_text(json.dumps(rows), encoding="utf8")


cap = pd.DataFrame({y: P["c"].loc[:f"{y}-12-10"].iloc[-1] * P["shares"] for y in (2023, 2024, 2025)})
cap[2026] = P["c"].iloc[-1] * P["shares"]
codes = cap.index[(cap < 1300e8).any(axis=1)].tolist()
print("対象", len(codes), flush=True)
with cf.ThreadPoolExecutor(6) as ex:
    for i, _ in enumerate(ex.map(job, codes)):
        if i % 200 == 0:
            print(i, len(list(OUT.glob("*.json"))), "bad", bad[0], flush=True)
print("end", len(list(OUT.glob("*.json"))), "stopped" if stop.is_set() else "ok")
sys.exit(1 if stop.is_set() else 0)
