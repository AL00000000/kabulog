"""+20%に届いた決算(と指定した行)について、決算と同じ日の説明資料などのPDF(IRBANKに残っている分)とログミーFinanceの書き起こしを集め、
「前回の決算の資料には無かった、目標・見通し・還元などの文」を候補として抜き出す。

保存先(公開しない): local/materials/{code}_{反応日}/  … PDF・テキスト・ログミー本文・candidates.json
公開側に出すもの : cache/materials.json の docs(IRBANKのPDFへのリンク)・logmi(記事へのリンク)・why(Claudeが読んで書いた一言)
                   ※ログミーの本文は公開側に載せない(転載の許諾が規約に書かれていないため)

使い方: python collect_materials.py [--since 2023-12-19] [--status 達成] [--code 4475 --react 2026-11-06]
"""
import argparse
import datetime as dt
import html
import json
import re
import subprocess
import time
from pathlib import Path

import requests

import build

HERE = Path(__file__).parent
CACHE = HERE / "cache"
LOCAL = HERE / "local"
MAT = LOCAL / "materials"
LOGMI = LOCAL / "logmi"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# 決算と一緒に出る資料のうち、きっかけになりやすいもの
DOC_RE = re.compile(r"説明資料|プレゼン|説明会|中期経営計画|中計|成長可能性|補足|質疑|Q&A|ＱＡ|FAQ|よくあるご質問|配当|自己株式|株主還元|業績予想|上方修正|修正に関する|ガイダンス|経営方針|事業計画|資本コスト|株式分割")
# 候補の文に含まれていてほしい言葉
KEY_RE = re.compile(r"目標|⽬標|前倒し|引き上げ|引上げ|上方修正|上⽅修正|過去最高|最高益|増配|復配|自己株式|⾃⼰株式|株主還元|中期経営計画|成長率|成⻑率|加速|黒字化|値上げ|価格改定|価格転嫁|受注|新製品|新サービス|提携|M&A|買収|ROE|PBR|配当性向|DOE|上回|上振|見通し|⾒通し|ARR|シェア|過去最|倍増|大幅|⼤幅")


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def norm(s: str) -> str:
    """PDFの互換文字(⽬→目など)を普通の字にそろえ、空白を詰める"""
    import unicodedata
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", " ", s).strip()


def pdf_url(when: str, doc_id: str) -> str:
    return f"https://f.irbank.net/pdf/{when[:10].replace('-', '')}/{doc_id}.pdf"


def get(url, path: Path, binary=True):
    if path.exists() and path.stat().st_size > 0:
        return True
    for k in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200 and (not binary or r.content[:4] == b"%PDF"):
                path.write_bytes(r.content)
                time.sleep(3)
                return True
            if r.status_code == 404:
                break
        except requests.RequestException:
            pass
        time.sleep(5 * (k + 1))
    time.sleep(3)
    return False


def pdf_text(pdf: Path) -> str:
    txt = pdf.with_suffix(".txt")
    if not txt.exists():
        sh(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(txt)])
    return txt.read_text(encoding="utf-8", errors="replace") if txt.exists() else ""


def ir_rows(code):
    p = CACHE / "ir" / f"{code}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def same_day_docs(code, ann: str):
    """決算短信と同じ日(〜翌日)に出た資料 [(提出日時, 題名, ID)]"""
    d0 = dt.date.fromisoformat(ann[:10])
    out = []
    for when, title, i in ir_rows(code):
        d = dt.date.fromisoformat(when[:10])
        if 0 <= (d - d0).days <= 1 and (build.is_tanshin(title) or DOC_RE.search(title)) and "訂正" not in title:
            out.append((when, title, i))
    return sorted(out)


def prev_tanshin_ann(code, ann: str):
    ev = [w for w, _ in build.tanshin_events(code) if w < ann[:10]]
    return ev[-1] if ev else None


# ---------- ログミー ----------
def logmi_name(code):
    p = LOGMI / "companies.json"
    m = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if code not in m:
        return None
    nm = m[code][1]
    return re.sub(r"株式会社|（株）|\(株\)|ホールディングス$", "", nm).strip() or nm


def logmi_cards(query: str, n: int):
    """検索結果の1ページ: [(記事ID, 題名, 開催日)]"""
    p = LOGMI / "search" / f"{re.sub(r'[^\w]', '_', query)}_{n}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        r = requests.get("https://finance.logmi.jp/search", params={"query": query, "page": n}, headers=H, timeout=30)
        p.write_text(r.text, encoding="utf-8")
        time.sleep(3)
    t = p.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r'aria-label="([^"]*?)の記事詳細へ移動"[^>]*href="/articles/(\d+)"', t):
        seg = t[m.end():m.end() + 3000]
        held = re.search(r"開催日.*?(\d{4}/\d\d/\d\d)", seg, re.S)
        out.append((m[2], html.unescape(m[1]), held[1].replace("/", "-") if held else None))
    return out


def logmi_search(query: str, since: str, max_pages=15):
    """開催日が since 以降の記事を、新しい順の検索結果から集める(since より古くなったら止める)"""
    out = []
    for n in range(1, max_pages + 1):
        cards = logmi_cards(query, n)
        if not cards:
            break
        out += [c for c in cards if c[2] and c[2] >= since]
        dates = [c[2] for c in cards if c[2]]
        if dates and min(dates) < since:
            break
    return out


def logmi_article(aid: str):
    p = LOGMI / "articles" / f"{aid}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        r = requests.get(f"https://finance.logmi.jp/articles/{aid}", headers=H, timeout=30)
        p.write_text(r.text, encoding="utf-8")
        time.sleep(3)
    t = p.read_text(encoding="utf-8")
    title = re.search(r"<title>\s*(.*?)\s*</title>", t, re.S)
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    txt = html.unescape(re.sub(r"<[^>]+>", "\n", body))
    txt = re.sub(r"\n\s*\n+", "\n", txt)
    held = re.search(r"開催日\s*(\d{4}/\d\d/\d\d)", txt)
    code = re.search(r"（\s*(\w{4})\s*）", txt)
    return dict(id=aid, title=html.unescape(title[1]).split(" - ログミー")[0] if title else "",
                held=held[1].replace("/", "-") if held else None, code=code[1] if code else None, text=txt)


def logmi_for(code, ann: str):
    q = logmi_name(code)
    if not q:
        return []
    d0 = dt.date.fromisoformat(ann[:10])
    since = (d0 - dt.timedelta(days=1)).isoformat()
    until = (d0 + dt.timedelta(days=40)).isoformat()
    hits = []
    for aid, title, held in logmi_search(q, since):
        if held > until:
            continue
        a = logmi_article(aid)
        if a["code"] == code:
            hits.append(a)
    return hits


# ---------- 候補の文 ----------
def sentences(text: str):
    t = norm(text)
    parts = re.split(r"(?<=[。!?！？])|\s{2,}|●|・|■|◆|○", t)
    return [p.strip() for p in parts if 12 <= len(p.strip()) <= 220]


def candidates(cur: str, prev: str, limit=25):
    prev_set = set(norm(s) for s in sentences(prev))
    prev_join = norm(prev)
    out = []
    for s in sentences(cur):
        if not KEY_RE.search(s) or s in prev_set:
            continue
        # 数字を伏せて同じ文が前回にもあれば、数字が変わっただけ → 後ろへ
        shape = re.sub(r"[\d,.]+", "#", s)
        same_shape = shape in {re.sub(r"[\d,.]+", "#", p) for p in prev_set}
        new = s[:30] not in prev_join
        score = len(KEY_RE.findall(s)) + (2 if new else 0) - (2 if same_shape else 0)
        out.append((score, s))
    seen, res = set(), []
    for sc, s in sorted(out, key=lambda x: -x[0]):
        if s in seen:
            continue
        seen.add(s)
        res.append(s)
        if len(res) >= limit:
            break
    return res


def collect(row):
    code, react, ann = row["code"], row["react"], row["ann"]
    d = MAT / f"{code}_{react.replace('-', '')}"
    d.mkdir(parents=True, exist_ok=True)
    docs, texts = [], []
    for when, title, i in same_day_docs(code, ann):
        url = pdf_url(when, i)
        f = d / f"{i}.pdf"
        ok = get(url, f)
        docs.append([title, url, ok])
        if ok and not build.is_tanshin(title):
            texts.append(pdf_text(f))
        elif ok and build.is_tanshin(title):
            texts.append(pdf_text(f)[:20000])  # 短信は経営成績の説明の部分(前半)だけ
    # 前回の決算の資料(比較用)
    prev_ann = prev_tanshin_ann(code, ann)
    ptexts = []
    if prev_ann:
        pd_ = MAT / "_prev" / f"{code}_{prev_ann[:10].replace('-', '')}"
        pd_.mkdir(parents=True, exist_ok=True)
        for when, title, i in same_day_docs(code, prev_ann):
            f = pd_ / f"{i}.pdf"
            if get(pdf_url(when, i), f):
                ptexts.append(pdf_text(f)[:20000] if build.is_tanshin(title) else pdf_text(f))
    lg = logmi_for(code, ann)
    for a in lg:
        (d / f"logmi_{a['id']}.txt").write_text(a["text"], encoding="utf-8")
    cand = candidates("\n".join(texts + [a["text"] for a in lg]), "\n".join(ptexts))
    info = dict(code=code, name=row["name"], react=react, ann=ann, prev_ann=prev_ann,
                docs=[[t, u] for t, u, ok in docs if ok], docs_missing=[t for t, u, ok in docs if not ok],
                logmi=[[a["title"], f"https://finance.logmi.jp/articles/{a['id']}", a["held"]] for a in lg],
                candidates=cand)
    (d / "candidates.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2013-11-01")
    ap.add_argument("--status", default="達成")
    ap.add_argument("--code")
    ap.add_argument("--react")
    a = ap.parse_args()
    data = json.loads((HERE.parent / "docs" / "data_kessanjump" / "data.json").read_text(encoding="utf-8"))
    rows = [r for r in data["rows"] if r["react"] >= a.since and (not a.status or r["status"] == a.status)]
    if a.code:
        rows = [r for r in data["rows"] if r["code"] == a.code and (not a.react or r["react"] == a.react)]
    mp = CACHE / "materials.json"
    mats = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    for n, r in enumerate(sorted(rows, key=lambda r: r["react"], reverse=True), 1):
        info = collect(r)
        k = f"{r['code']}|{r['react']}"
        m = mats.setdefault(k, {})
        m["docs"] = [[re.sub(r"〔.*?〕|\(連結\)", "", t)[:40], u] for t, u in info["docs"] if not build.is_tanshin(t)]
        m["logmi"] = [[f"{h}開催", u] for t, u, h in info["logmi"]]
        mp.write_text(json.dumps(mats, ensure_ascii=False, indent=1), encoding="utf-8")
        print(n, len(rows), k, "資料", len(info["docs"]), "欠け", len(info["docs_missing"]), "ログミー", len(info["logmi"]), "候補", len(info["candidates"]), flush=True)


if __name__ == "__main__":
    main()
