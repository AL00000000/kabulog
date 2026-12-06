# -*- coding: utf-8 -*-
"""TradingView の「テクニカル評価」(Recommend.All / .MA / .Other)を日足OHLCVから計算し直す。

規則は TradingView ヘルプ「Technical Ratings」(support/solutions/43000614331)の記述どおり。
ヘルプに定義の無い部分(一目の先行スパンのずらし・Stoch RSI と Bull Bear Power の「上昇/下降トレンド」)は
実際の値(2026-12-04のPO銘柄33件)と照合して決めた。照合結果は build_po_history.py の注記に書く。
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _rma(s, n):
    return s.ewm(alpha=1 / n, adjust=False).mean()


def _wma(s, n):
    w = np.arange(1, n + 1, dtype=float)
    return s.rolling(n).apply(lambda x: np.dot(x, w) / w.sum(), raw=True)


def _sig(buy, sell, valid):
    out = pd.Series(np.where(buy, 1.0, np.where(sell, -1.0, 0.0)), index=valid.index)
    return out.where(valid)


def ratings(df: pd.DataFrame, ichi_shift: int = 25, trend: str = "sma50", pooled: bool = False) -> pd.DataFrame:
    """df: 列 o,h,l,c,v(日付順)。返り値: 列 ma, osc, all"""
    o, h, l, c, v = (df[k].astype(float) for k in "ohlcv")
    ma_sigs = []
    for n in (10, 20, 30, 50, 100, 200):
        for m in (c.rolling(n).mean(), c.ewm(span=n, adjust=False).mean()):
            ma_sigs.append(_sig(m < c, m > c, m.notna()))
    hma = _wma(2 * _wma(c, 4) - _wma(c, 9), 3)
    ma_sigs.append(_sig(hma < c, hma > c, hma.notna()))
    vw = (c * v).rolling(20).sum() / v.rolling(20).sum()
    ma_sigs.append(_sig(vw < c, vw > c, vw.notna()))
    don = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    conv, base = don(9), don(26)
    la, lb = ((conv + base) / 2).shift(ichi_shift), don(52).shift(ichi_shift)
    ma_sigs.append(_sig((la > lb) & (base > la) & (conv > base) & (c > conv),
                        (la < lb) & (base < la) & (conv < base) & (c < conv), lb.notna()))

    if trend == "sma50":
        up = c > c.rolling(50).mean()
    elif trend == "ema50":
        up = c > c.ewm(span=50, adjust=False).mean()
    elif trend == "sma20":
        up = c > c.rolling(20).mean()
    else:
        up = pd.Series(True, index=c.index)
    dn = ~up if trend != "none" else pd.Series(True, index=c.index)

    os_ = []
    d = c.diff()
    rsi = 100 - 100 / (1 + _rma(d.clip(lower=0), 14) / _rma((-d).clip(lower=0), 14))
    os_.append(_sig((rsi < 30) & (rsi > rsi.shift()), (rsi > 70) & (rsi < rsi.shift()), rsi.notna()))
    ll, hh = l.rolling(14).min(), h.rolling(14).max()
    k = (100 * (c - ll) / (hh - ll)).rolling(3).mean()
    dd = k.rolling(3).mean()
    os_.append(_sig((k < 20) & (dd < 20) & (k > dd), (k > 80) & (dd > 80) & (k < dd), dd.notna()))
    tp = (h + l + c) / 3
    sm = tp.rolling(20).mean()
    md = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (tp - sm) / (0.015 * md)
    os_.append(_sig((cci < -100) & (cci > cci.shift()), (cci > 100) & (cci < cci.shift()), cci.notna()))
    upm, dnm = h.diff(), -l.diff()
    pdm = pd.Series(np.where((upm > dnm) & (upm > 0), upm, 0.0), index=c.index)
    ndm = pd.Series(np.where((dnm > upm) & (dnm > 0), dnm, 0.0), index=c.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = _rma(tr, 14)
    pdi, ndi = 100 * _rma(pdm, 14) / atr, 100 * _rma(ndm, 14) / atr
    adx = _rma(100 * (pdi - ndi).abs() / (pdi + ndi), 14)
    os_.append(_sig((pdi > ndi) & (adx > 20) & (adx > adx.shift()), (pdi < ndi) & (adx > 20) & (adx < adx.shift()), adx.notna()))
    hl2 = (h + l) / 2
    ao = hl2.rolling(5).mean() - hl2.rolling(34).mean()
    a1, a2 = ao.shift(), ao.shift(2)
    os_.append(_sig(((ao > 0) & (a1 <= 0)) | ((ao > 0) & (a1 > 0) & (ao > a1) & (a1 < a2)),
                    ((ao < 0) & (a1 >= 0)) | ((ao < 0) & (a1 < 0) & (ao < a1) & (a1 > a2)), a2.notna()))
    mom = c - c.shift(10)
    os_.append(_sig(mom > mom.shift(), mom < mom.shift(), mom.shift().notna()))
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sg = macd.ewm(span=9, adjust=False).mean()
    os_.append(_sig(macd > sg, macd < sg, c.shift(33).notna()))
    rl, rh = rsi.rolling(14).min(), rsi.rolling(14).max()
    sk = (100 * (rsi - rl) / (rh - rl)).rolling(3).mean()
    sd = sk.rolling(3).mean()
    os_.append(_sig(dn & (sk < 20) & (sd < 20) & (sk > sd), up & (sk > 80) & (sd > 80) & (sk < sd), sd.notna()))
    wr = -100 * (hh - c) / (hh - ll)
    os_.append(_sig((wr < -80) & (wr > wr.shift()), (wr > -20) & (wr < wr.shift()), wr.notna()))
    e13 = c.ewm(span=13, adjust=False).mean()
    bull, bear = h - e13, l - e13
    os_.append(_sig(up & (bear < 0) & (bear > bear.shift()), dn & (bull > 0) & (bull < bull.shift()), bear.shift().notna()))
    bp = c - pd.concat([l, c.shift()], axis=1).min(axis=1)
    tr2 = pd.concat([h, c.shift()], axis=1).max(axis=1) - pd.concat([l, c.shift()], axis=1).min(axis=1)
    av = lambda n: bp.rolling(n).sum() / tr2.rolling(n).sum()
    uo = 100 * (4 * av(7) + 2 * av(14) + av(28)) / 7
    os_.append(_sig(uo > 70, uo < 30, uo.notna()))

    M, O = pd.concat(ma_sigs, axis=1), pd.concat(os_, axis=1)
    ma, osc = M.mean(axis=1), O.mean(axis=1)
    allr = pd.concat([M, O], axis=1).mean(axis=1) if pooled else (ma + osc) / 2
    return pd.DataFrame({"ma": ma, "osc": osc, "all": allr})
