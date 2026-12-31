"""株探から、時価総額（億円）と直近20日平均の売買代金（億円）を取る。取れなければ None。"""
import functools
import html
import re
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def _get(url):
    time.sleep(3)   # 株探へは3秒あける
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="ignore")
        except Exception:
            time.sleep(3 * (i + 1))
    return ""


@functools.lru_cache(maxsize=None)
def mcap_turnover(code4):
    s = _get(f"https://kabutan.jp/stock/?code={code4}")
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))
    mcap = None
    m = re.search(r"時価総額 ([\d,\.]+) (兆)? ?([\d,\.]+)? ?億円", t)
    if m:
        if m.group(2):
            mcap = float(m.group(1).replace(",", "")) * 10000 + float((m.group(3) or "0").replace(",", ""))
        else:
            mcap = float(m.group(1).replace(",", ""))
    rows = [ln.split(",") for ln in _get(f"https://kabutan.jp/stock/read?c={code4}&m=1&k=1").splitlines()[1:]]
    vals = []
    for r in rows[:20]:
        try:
            vals.append(float(r[6]))  # 売買代金（百万円）
        except (IndexError, ValueError):
            pass
    turnover = round(sum(vals) / len(vals) / 100, 2) if vals else None
    return mcap, turnover
