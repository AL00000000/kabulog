"""ログミーFinanceの記事(決算説明会などの書き起こし)を全件、手元に保存する。公開しない(local/ は .gitignore 済み)。

保存先: local/logmi/archive/
  text/{開催年}/{開催日}_{コード}_{記事ID}.md … 本文だけ(メニュー・新着欄は除く)。頭に題名・会社・日付・URL
  html/{記事ID}.html.gz                        … 元のHTML(抽出をやり直すときのため)
  index.jsonl                                  … 1行1記事の目録(id/code/company/event/title/held/published/chars/file)
  list.json                                    … 記事IDの一覧(検索結果を最後のページまでたどったもの)
  archive.log / failed.json

- 1件ごとに3秒あける。429/403/5xx が続いたら止まる(相手に負荷をかけない)。
- 途中で止まっても、もう一度実行すれば続きから。2回目以降は新しい記事だけ足す。

使い方: python logmi_archive.py [--limit 5] [--list-pages 2]
"""
import argparse
import datetime as dt
import gzip
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

BASE = "https://finance.logmi.jp"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
LOGMI = Path(__file__).parent / "local" / "logmi"
OUT = LOGMI / "archive"
WAIT = 3
S = requests.Session()
S.headers.update(H)


class Blocked(Exception):
    pass


def log(*a):
    line = f"{dt.datetime.now():%m-%d %H:%M:%S} " + " ".join(map(str, a))
    print(line, flush=True)
    with open(OUT / "archive.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fetch(url, **params):
    """200なら本文、404なら None。拒否や障害が続くときは Blocked"""
    for k in range(5):
        try:
            r = S.get(url, params=params or None, timeout=60)
            time.sleep(WAIT)
            if r.status_code == 200:
                return r.content.decode("utf-8", errors="replace")
            if r.status_code in (404, 410):
                return None
            why = r.status_code
        except requests.RequestException as e:
            why = type(e).__name__
        log("再試行", k + 1, why, url)
        time.sleep(60 * (k + 1))
    raise Blocked(url)


def save(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def build_list(max_pages=None):
    """新しい順の検索結果をたどる。前回最後まで取れていれば、知っている記事だけのページで止める"""
    p = OUT / "list.json"
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"ids": [], "complete": False}
    known, n = set(st["ids"]), 1
    while max_pages is None or n <= max_pages:
        t = fetch(f"{BASE}/search", page=n)
        ids = list(dict.fromkeys(re.findall(r'の記事詳細へ移動"[^>]*href="/articles/(\d+)"', t or "")))
        if n == 1:
            tot = re.search(r"([\d,]+) ?(?:<!-- -->)?件", t or "")
            st["site_total"] = int(tot[1].replace(",", "")) if tot else None
            if not ids:
                raise RuntimeError("検索結果の1ページ目から記事を読めない(ページの作りが変わった可能性)")
        if not ids:
            st["complete"] = True
            break
        new = [i for i in ids if i not in known]
        known.update(new)
        st["ids"] += new
        if not st["complete"]:  # 差分更新の途中で保存すると、止まったときに次回の打ち切りが早すぎて抜けるので最後にだけ保存
            save(p, json.dumps(st).encode())
        if n % 20 == 0:
            log("一覧", n, "ページ", len(known), "件")
        if st["complete"] and not new:
            break
        n += 1
    save(p, json.dumps(st).encode())
    log("一覧 完了", len(known), "件 / サイト表示", st.get("site_total"), "件")
    return sorted(known, key=int, reverse=True)


def plain(s):
    s = re.sub(r"<(?:script|style|svg).*?</(?:script|style|svg)>|<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<h[1-6][^>]*>", "\n\n## ", s)
    s = re.sub(r"<li[^>]*>", "\n- ", s)
    s = re.sub(r"<br[^>]*>|</?(?:p|div|section|h[1-6]|tr|ul|ol|table|blockquote|figure)[^>]*>", "\n", s)
    s = re.sub(r"</t[dh]>", " | ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def parse(aid, t):
    a = t.find('id="article_body"')
    if a < 0:
        return None
    a = t.index(">", a) + 1
    e = t.find('class="articles_share_buttons', a)
    if e < 0:
        return None
    body = plain(t[a:t.rfind("<", a, e)])
    head = t[t.rfind("<header", 0, a):a]

    def one(pat, src=head):
        m = re.search(pat, src, re.S)
        return html.unescape(re.sub(r"<[^>]+>", "", m[1])).strip() if m else ""
    # 会社名と銘柄コードは記事の会社欄から。無い記事(銘柄紹介など)は空のまま
    company = one(r'provider_name[^>]*>(.*?)</p>').removeprefix("提供：")
    return dict(id=aid, code="" if not company else one(r"（(?:<!-- -->)?\s*(\d[0-9A-Z]{3})\s*(?:<!-- -->)?）", t[t.find("<main"):t.find("articles_recommended")]),
                company=company,
                event=one(r'articles_log_name[^>]*>(.*?)</p>'), title=one(r"<h1[^>]*>(.*?)</h1>"),
                held=one(r'<time dateTime="([\d-]+)">開催日'), published=one(r'<time dateTime="([\d-]+)">公開日'),
                tags=[html.unescape(x) for x in re.findall(r'Tag_name[^>]*>(.*?)</span>', head)],
                chars=len(body), url=f"{BASE}/articles/{aid}"), body


def article(aid):
    gz = OUT / "html" / f"{aid}.html.gz"
    old = LOGMI / "articles" / f"{aid}.html"  # collect_materials.py が取った分は取り直さない
    if gz.exists():
        t = gzip.decompress(gz.read_bytes()).decode("utf-8")
    elif old.exists():
        t = old.read_text(encoding="utf-8")
    else:
        t = fetch(f"{BASE}/articles/{aid}")
        if t is None:
            return "404"
    got = parse(aid, t)
    if not got or not got[1]:
        return "本文なし"
    if not gz.exists():
        save(gz, gzip.compress(t.encode("utf-8")))
    m, body = got
    day = m["held"] or m["published"] or "0000-00-00"
    f = OUT / "text" / day[:4] / f"{day}_{m['code'] or '----'}_{aid}.md"
    top = "\n".join(["# " + m["title"], "", f"- 会社: {m['company']}（{m['code'] or 'コード不明'}）", f"- 催し: {m['event']}",
                     f"- 開催日: {m['held']} / 公開日: {m['published']}", f"- 出典: {m['url']}", "", ""])
    save(f, (top + body + "\n").encode("utf-8"))
    m["file"] = f.relative_to(OUT).as_posix()
    with open(OUT / "index.jsonl", "a", encoding="utf-8") as fp:
        fp.write(json.dumps(m, ensure_ascii=False) + "\n")
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--list-pages", type=int)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'win32':  # 動いている間だけスリープさせない(終われば元どおり・画面は消える)
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    ids = build_list(a.list_pages)
    ix = OUT / "index.jsonl"
    done = {json.loads(l)["id"] for l in ix.read_text(encoding="utf-8").splitlines() if l.strip()} if ix.exists() else set()
    todo = [i for i in ids if i not in done][:a.limit]
    log("本文 開始 残り", len(todo), "件・保存済み", len(done), "件")
    fails, row = {}, 0
    for n, aid in enumerate(todo, 1):
        r = article(aid)
        if isinstance(r, str):
            fails[aid], row = r, row + 1
            log("失敗", aid, r)
            save(OUT / "failed.json", json.dumps(fails, ensure_ascii=False).encode())
            if row >= 20:
                raise RuntimeError("20件続けて本文を読めない。ページの作りが変わったか、拒否されている")
        else:
            row = 0
        if n % 100 == 0:
            log("本文", n, "/", len(todo))
    save(OUT / "failed.json", json.dumps(fails, ensure_ascii=False).encode())
    log("完了 保存", len(done) + len(todo) - len(fails), "件・失敗", len(fails), "件")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("中断", type(e).__name__, e, "→ もう一度実行すれば続きから")
        raise
