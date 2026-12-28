# -*- coding: utf-8 -*-
"""PDFのページから表を取り出して表示する(pdftotext -layout で列が崩れる会社用)。
  python shoukai/table.py <PDFのURLかパス> [キーワード …] [--pages 12-14] [--words]
キーワードを含むページだけ出す。表として取れないときは --words で、同じ高さの文字を1行にまとめて出す。"""
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import pymupdf

a = sys.argv[1:]
src = a.pop(0)
pages = words = None
if "--pages" in a:
    i = a.index("--pages"); lo, _, hi = a[i + 1].partition("-"); pages = range(int(lo) - 1, int(hi or lo)); del a[i:i + 2]
if "--words" in a:
    a.remove("--words"); words = True
if src.startswith("http"):
    p = Path(tempfile.gettempdir()) / ("shoukai_" + re.sub(r"\W", "_", src[-40:]))
    if not p.exists():
        subprocess.run(["curl", "-s", "-A", "kabulog-shoukai/1.0", "-o", str(p), src], check=True)
    src = str(p)
doc = pymupdf.open(src)
for n in (pages or range(len(doc))):
    pg = doc[n]
    t = unicodedata.normalize("NFKC", pg.get_text())
    if a and not all(k in t for k in a):
        continue
    print(f"=== ページ {n + 1}")
    if words:
        rows = {}
        for x0, y0, x1, y1, w, *_ in pg.get_text("words"):
            rows.setdefault(round(y0 / 3), []).append((x0, unicodedata.normalize("NFKC", w)))
        for y in sorted(rows):
            print(" | ".join(w for _, w in sorted(rows[y])))
        continue
    for tb in pg.find_tables().tables:
        for r in tb.extract():
            print(" | ".join(unicodedata.normalize("NFKC", (c or "")).replace("\n", " ") for c in r))
        print("---")
