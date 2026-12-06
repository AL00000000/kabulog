# -*- coding: utf-8 -*-
"""銘柄名を一般的な略称に縮める(表の横幅を詰めるため)。

1. 全角英数記号を半角に
2. よくある長い語を定番の略に: ホールディングス→HD、フィナンシャル・グループ→FG、末尾のグループ→G 等
3. それでも11文字以上なら short_names.json(株探のランキング等で使われる略称)を使う
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

_MAP = None
OVERRIDE = {"3626": "TIS"}   # TradingViewの表記が「ＴＩＳＩ」になっている
RULES = [
    ("フィナンシャル・グループ", "FG"), ("フィナンシャルグループ", "FG"),
    ("ホールディングス", "HD"), ("ホールディング", "HD"),
    ("コーポレーション", ""), ("株式会社", ""), ("（株）", ""), ("(株)", ""),
    ("インターナショナル", "インター"),
]


def _half(s: str) -> str:
    out = []
    for ch in s:
        n = unicodedata.normalize("NFKC", ch)
        out.append(n if len(n) == 1 and (n.isascii()) else ch)
    return "".join(out)


def short(code: str, name: str | None) -> str:
    global _MAP
    if not name:
        return code
    if code in OVERRIDE:
        return OVERRIDE[code]
    s = _half(name).strip()
    for a, b in RULES:
        if b == "HD":
            s = re.sub(r"(?<=[A-Za-z0-9&])" + re.escape(a), " HD", s)
        s = s.replace(_half(a), b)
    s = s.replace("・HD", "HD").replace("・FG", "FG")
    s = re.sub(r"・?グループ$", "G", s)
    s = s.replace("・", "") if len(s) > 10 else s
    if len(s) > 10:
        if _MAP is None:
            p = Path(__file__).with_name("short_names.json")
            _MAP = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        alt = _MAP.get(code)
        if alt:
            alt = _half(alt)
            if len(alt) < len(s):
                s = alt
    return s
