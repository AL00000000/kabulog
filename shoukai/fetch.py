# -*- coding: utf-8 -*-
"""個別銘柄紹介(docs/shoukai.html)の材料を集める。キー不要。
  python3 shoukai/fetch.py 7832 [9412 …] [--cache DIR]
開示の一覧は yanoshin の TDnet API、本文は東証の公開ページ(www2.jpx.co.jp/disc・約5年分)。
DIR/<コード>/ に、直近の決算短信・直近2回の決算説明資料・この5年の通期決算短信・業績予想の修正のテキストと index.txt を置く。
index.txt に、通期短信ごとのセグメント情報の抜き出しと、修正の一覧(題名と本文の先頭)を書く。数字は必ずこのテキストと突き合わせること。"""
import json
import re
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else Path("/tmp/shoukai")
UA = "kabulog-shoukai/1.0 (https://al00000000.github.io/kabulog/)"


def curl(url, out):
    r = subprocess.run(["curl", "-s", "--retry", "3", "-A", UA, "-m", "90", "-o", str(out), "-w", "%{http_code}", url], capture_output=True, text=True)
    return r.stdout == "200"


def text(code, item, name):
    d = CACHE / code
    t = d / f"{name}.txt"
    if t.exists():
        return t.read_text(encoding="utf-8")
    m = re.search(r"/(\d{18})\.pdf", item["document_url"])
    if not m:
        return ""
    url = f"https://www2.jpx.co.jp/disc/{code}0/{m.group(1)}.pdf"
    pdf = d / f"{name}.pdf"
    if not curl(url, pdf):
        return ""
    s = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    s = f"出どころ: {url}\n題名: {item['title']}\n開示: {item['pubdate']}\n" + unicodedata.normalize("NFKC", s)
    t.write_text(s, encoding="utf-8")
    pdf.unlink()
    return s


def segment(s, n=9000):
    """セグメント情報の表のあたり"""
    ps = s.split("\f")
    hit = [i for i, p in enumerate(ps) if re.search(r"(報告セグメント|セグメント(利益|売上|情報)|セグメント間)", p) and len(re.findall(r"\d{1,3}(?:,\d{3})+", p)) > 25]
    return "\n".join(ps[i] for i in hit[-4:])[:n] if hit else "(セグメントの表が見つからない)"


def one(code):
    d = CACHE / code
    d.mkdir(parents=True, exist_ok=True)
    lst = d / "list.json"
    if not curl(f"https://webapi.yanoshin.jp/webapi/tdnet/list/{code}.json?limit=300", lst):
        return f"{code} 一覧が取れない"
    items = [i.get("Tdnet", i) for i in json.loads(lst.read_text(encoding="utf-8"))["items"]]
    nk = lambda t: unicodedata.normalize("NFKC", t["title"]).replace(" ", "")
    tan = [t for t in items if "決算短信" in nk(t) and not re.search("訂正|補足|説明|補完", nk(t)) and t["pubdate"] > "2021-12"]
    full = [t for t in tan if not re.search("四半期|中間", nk(t))]
    rev = [t for t in items if re.search("業績予想|差異", nk(t)) and re.search("修正|差異", nk(t)) and t["pubdate"] > "2021-12"]
    out = [f"### {code} {items[0]['company_name'] if items else ''}"]
    for k, t in enumerate(([tan[0]] if tan and tan[0] not in full else []) + full[:5]):
        nm = ("latest" if t not in full else "FY") + "_" + t["pubdate"][:10]
        s = text(code, t, nm)
        out.append(f"\n===== {t['pubdate'][:10]} {nk(t)} =====\n" + segment(s, 9000 if k < 2 else 5000))
    # 決算説明資料(直近2回)。商品別の売上や、短信に無い内訳が載ることが多い。index.txt には載せず、全文を読む
    setsu = [t for t in items if re.search("決算説明|説明会資料|決算補足|プレゼンテーション", nk(t)) and not re.search("訂正|動画|書き起こし", nk(t))]
    for t in setsu[:2]:
        text(code, t, "setsumei_" + t["pubdate"][:10])
    # 事業の売却・分離・撤退・中期計画などの開示の題名(本文は取らない)
    ev = [t for t in items if re.search("譲渡|売却|分割|撤退|事業の再編|構造改革|中期経営計画|子会社の異動|資本業務提携|公開買付", nk(t)) and t["pubdate"] > "2021-12"]
    out.append("\n===== 事業の売却・再編などの開示(題名だけ) =====")
    out += [f"-- {t['pubdate'][:10]} {nk(t)}  {t['document_url']}" for t in ev[:25]]
    out.append("\n===== 業績予想の修正・差異 =====")
    for t in rev[:14]:
        s = text(code, t, "rev_" + t["pubdate"][:10])
        m = re.search(r"前回(発表)?予想.{0,1200}", s, re.S)
        out.append(f"-- {t['pubdate'][:10]} {nk(t)}\n" + (re.sub(r"\n\s*\n+", "\n", m.group(0)) if m else ""))
    (d / "index.txt").write_text("\n".join(out), encoding="utf-8")
    return f"{code} {items[0]['company_name'] if items else ''} 通期{len(full)} 修正{len(rev)} index {len(chr(10).join(out))}字"


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--cache" in a:
        del a[a.index("--cache"):a.index("--cache") + 2]
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(one, a):
            print(r, flush=True)
