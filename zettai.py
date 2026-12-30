# -*- coding: utf-8 -*-
"""株ログの「ニュース監視」タブ(旧「絶対確認」。NEW欄に常に置く)のニュースを集め、監視条件に当たったものだけ知らせる。

本人の言葉(原文ママ)：
  2026-12-27「カブログのニューのところに絶対確認っていう通知用のタブを追加して、そこに出すようにしてほしいな。」
  2026-12-28「それを、ニュース監視にして、で、監視するキーワードや話題について、カブログ側からも追加できるような UI にしてほしい。
             で、ニュースが追加されたことについては new にならずに、監視対象のニュースが出た時だけ new になるようにしてほしい。」
  2026-12-28「このタブに、レゾナックの社長に関する話題、大きなニュースが出たら通知と追加。」

しくみ(以下はAIが決めたもの):
  監視の設定  docs/data_zettai/watches.json … タブの「＋監視を追加」から GitHub トークンで直接書き換えられる。ここでも手で直せる。
    {id, name, code(任意), queries:[Googleニュースで集める語], rules:[条件], what(説明), now(いまの状況・任意)}
    条件は1行1つ。スペース区切りは「全部含む」、| 区切りは「どれか」。例「レゾナック 社長|髙橋秀仁」。どれか1行に当たれば監視ヒット。
    kaiji_rules(任意・code が要る) … その会社の適時開示も見て、表題をこの条件で判定する(書き方は rules と同じ。会社名は入れない)。
      Googleニュースは適時開示を取りこぼすため(本人の依頼 2026-12-30「新日本科学の経営陣がガラッと変わるような出来事があったら通知」)
    kaiji_body(任意) … {title: 条件, terms: [語]}。表題が条件に当たり、PDFの本文にどれかの語があれば当たり(表題に事業名が無い子会社の譲渡などを拾う)
    codes(任意) … {会社名: コード}。何社もまとめて見る監視（サイゼリヤ型。kessan_read/neage.py が自動で書き換える）
    founder(任意) … 創業家の人の名前。先頭が今のCEO。人事の開示は表題だけでは知らせず、PDFの本文でこの人たちが退く・代表権かCEOを失うときだけ当たりにする
      (本人の指示 2026-12-30「中田家以外が経営するようになったら通知するっていうだけでいいや」＝新日本科学の永田家。音声入力の誤変換)
    見出し(とRSSの説明文)だけで判定する。全角半角・大小文字・髙/高 の違いは無視。
  集めたニュース  docs/data_zettai/data.json … 監視ごとの最近のニュース(ヒットでないものも見せる)と、ヒットの一覧。
    new_at は「監視を始めた後に初めて見つけたヒット」があったときだけ進む(index.html のNEWの判定)。ニュースが増えただけでは進まない。
    監視を足した直後の1回目に見つかったものは「監視前から出ていたニュース」として載せるだけで、NEWも通知も出さない。
  通知  Discord(webhooks.json の "zettai")。ヒット1件ずつ。時価総額・売買代金(20日平均)を添える。

  python zettai.py collect [--no-notify] [--no-pull]   … ニュースを集める(タスク \\StockAutomation\\news-watch が30分ごと)
  python zettai.py collect --fast   … 適時開示だけを見る(タスク \\StockAutomation\\news-watch-fast が平日8〜20時に5分ごと。
                                       本人の指示 2026-12-30「開示が出たらすぐに教えて」)
  python zettai.py add ID --title … --detail … --status 正式発表|報道・未確定 --date YYYY-MM-DD --src URL…
                                                        … 手で確かめたお知らせを載せる(ヒット扱い・NEWが付く)。--no-push で push しない
"""
import argparse
import datetime as dt
import email.utils
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIR = ROOT / "docs" / "data_zettai"
OUT = DIR / "data.json"
WATCHES = DIR / "watches.json"
JST = dt.timezone(dt.timedelta(hours=9))
KEEP_PLAIN = 40          # 監視ごとに残すヒットでないニュースの件数
KEEP_HIT_DAYS = 365
CHECK_EVERY = dt.timedelta(hours=3)   # 何も変わらないときに「最終確認」を書き直す間隔(コミットを増やしすぎない)
UA = {"User-Agent": "Mozilla/5.0 (kabulog news-watch)"}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    return s.replace("髙", "高").replace("﨑", "崎")


def rule_hit(rule, text):
    """rule: 'A B|C' → A を含み、かつ B か C を含む"""
    terms = [t for t in norm(rule).split() if t]
    return bool(terms) and all(any(o and o in text for o in t.split("|")) for t in terms)


def match(w, title, desc=""):
    text = norm(title + " " + desc)
    return [r for r in w.get("rules", []) if rule_hit(r, text)]


def quote(code):
    """時価総額(億円)と20日平均売買代金(億円)。取れないものは None(画面・通知では「不明」)"""
    q = {"asof": None, "cap_oku": None, "tv_oku": None}
    if not code:
        return q
    try:
        p = json.loads((ROOT / "docs/data_period/prices.json").read_text(encoding="utf-8"))
        s = p["stocks"][code]
        q["asof"], q["tv_oku"] = p["updated"], round(s["tv"] / 100)
        sh = json.loads((ROOT / "docs/data_kenshoc/shares.json").read_text(encoding="utf-8"))
        n = sh.get(code) or sh.get("shares", {}).get(code)
        n = n.get("n") if isinstance(n, dict) else n
        last = next(c for c in reversed(s["c"]) if c is not None)
        q["cap_oku"] = round(last * float(n) / 1e8) if n else None
    except (OSError, KeyError, TypeError, ValueError, StopIteration) as e:
        print(f"{code}: 時価総額・売買代金の一部が取れない: {e!r}", file=sys.stderr)
    if q["cap_oku"] is None:               # 株数の一覧に無い銘柄は、全銘柄の騰落率と一緒に取っている時価総額を使う
        try:
            r = json.loads((ROOT / "docs/data_stock/ret.json").read_text(encoding="utf-8"))["r"][code]
            q["cap_oku"] = round(r[2]) if r[2] else None
        except (OSError, KeyError, ValueError):
            pass
    return q


def quote_text(q):
    cap = "不明" if q.get("cap_oku") is None else (f"{q['cap_oku'] / 10000:.2f}兆円" if q["cap_oku"] >= 10000 else f"{q['cap_oku']:,}億円")
    tv = "不明" if q.get("tv_oku") is None else f"{q['tv_oku']:,}億円/日"
    return f"時価総額 {cap}・売買代金 {tv}(20日平均{'・' + q['asof'] + '時点' if q.get('asof') else ''})"


def google_news(q):
    u = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:7d") + "&hl=ja&gl=JP&ceid=JP:ja"
    for wait in (20, 40, None):            # 続けて取ると 429(アクセスしすぎ)で断られるので、間をあけて取り直す
        time.sleep(3)
        try:
            raw = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read()
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            time.sleep(wait)
    out = []
    for it in ET.fromstring(raw).iter("item"):
        title, src = it.findtext("title") or "", it.findtext("source") or ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            pub = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(JST).isoformat(timespec="minutes")
        except (TypeError, ValueError):
            pub = ""
        desc = re.sub(r"<[^>]+>", " ", it.findtext("description") or "")
        out.append({"title": title.strip(), "src": src, "url": it.findtext("link") or "", "pub": pub, "desc": desc})
    return out


def kaiji(code):
    """その会社の直近の適時開示(株探のニュース欄の「開示」・約15件)"""
    raw = urllib.request.urlopen(urllib.request.Request(f"https://kabutan.jp/stock/news?code={code}&nmode=3", headers=UA), timeout=30).read()
    t = raw.decode("utf-8", "replace")
    out = [{"title": html.unescape(re.sub(r"<[^>]+>", "", m[3])).strip(), "src": "適時開示", "url": m[2], "pub": m[1][:16] + "+09:00", "desc": "", "kaiji": True}
           for m in re.finditer(r'<time datetime="([^"]+)">[^<]*</time></td>\s*<td>.{0,120}?開示</div></td>\s*<td[^>]*><a href="(https://[^"]+)"[^>]*>(.*?)</a>', t, re.S)]
    if not out:
        raise ValueError("開示の一覧を読めない")
    return out


LEAVE = "退任|辞任|解任|解職|逝去|死去|相談役|顧問|名誉会長"


def pdf_text(url):
    import io
    import pypdf
    m = re.search(r"/pdf/(\d{8})/(\d+)", url)
    u = f"https://tdnet-pdf.kabutan.jp/{m[1]}/{m[2]}.pdf" if m else url
    raw = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
    return "".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(raw)).pages)


def founder_out(text, names):
    """人事の開示の本文から、創業家の人が退く・代表権を失う・CEOを外れる記載を探す。無ければ空文字"""
    t = re.sub(r"\s+", "", norm(text))
    t = t[t.find("下記"):] if "下記" in t else t            # 差出人の欄(代表者名)を除く
    top = re.split(r"取締役候補者|\(参考資料\)", t)[0]      # 「代表取締役の異動」の部分
    ns = [norm(n) for n in names]
    for n in ns:
        if re.search(rf"\((?:{LEAVE})\){n}", t) or re.search(rf"{n}(?:(?!\((?:退任|辞任|新任)\)|{'|'.join(ns)})[^。]){{0,40}}(?:{LEAVE})", top):
            return f"{n}氏が退く記載"
    boss = ns[0]
    # 新旧の表は「氏名(よみ) 新役職 旧役職」の順。新役職が代表取締役で始まらなければ代表権を失う
    m = re.search(rf"新役職.*?{boss}(?:\([^)]*\))?(.{{0,12}})", top)
    if m and not m[1].startswith("代表"):
        return f"{boss}氏が代表取締役を外れる記載"
    # 体制表の行(現役職・総会後)。片方にしかCEOが無ければ外れる
    ref = t.split("(参考資料)", 1)[1] if "(参考資料)" in t else ""
    m = re.search(rf"{boss}(.*?)(?=専務取締役|取締役副会長|代表取締役社長|代表取締役副社長|監査役|$)", ref)
    if m and "同左" not in m[1] and m[1].count("ceo") == 1:
        return f"{boss}氏がCEOを外れる記載"
    return ""


def kaiji_hits(w, it):
    it = {**it, "title": it["title"].replace("譲渡制限付", "")}      # 株式報酬の「譲渡」を事業の譲渡と取り違えない
    hits = match({"rules": w["kaiji_rules"]}, it["title"])
    b = w.get("kaiji_body")
    if b and not hits and any(rule_hit(r, norm(it["title"])) for r in b["title"]):
        try:
            text = re.sub(r"\s+", "", norm(pdf_text(it["url"])))
            found = [x for x in b["terms"] if norm(x) in text]
            hits = ["開示の本文に「" + "」「".join(found) + "」"] if found else []
        except Exception as e:                             # 読めないときは黙らずに知らせる
            hits = [f"本文を機械で読めず、要確認({type(e).__name__})"]
    if not w.get("founder"):
        return hits
    people = match({"rules": w.get("founder_rules", [])}, it["title"])
    if people:
        try:
            why = founder_out(pdf_text(it["url"]), w["founder"])
        except Exception as e:                             # 読めないときは黙らずに知らせる
            why = f"人事の開示。本文を機械で読めず、要確認({type(e).__name__})"
        hits += [why] if why else []
    return hits


def story_key(title):
    """同じ記事の転載(Yahoo!ニュース等)をまとめる鍵。かっこ書きの媒体名・記号を落とした頭30字"""
    t = re.sub(r"[(（][^()（）]{1,30}[)）]\s*$", "", norm(title))
    return re.sub(r"[\W_]+", "", t)[:30]


def notify(lines):
    sys.path.insert(0, str(ROOT))
    from webhook_config import get_webhook
    for chunk in lines:
        body = json.dumps({"content": chunk[:1990], "flags": 4}).encode("utf-8")   # flags=4: リンクの埋め込みを出さない
        req = urllib.request.Request(get_webhook("zettai"), data=body,
                                     headers={"Content-Type": "application/json", **UA})
        urllib.request.urlopen(req, timeout=30).read()


def load():
    d = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    d.setdefault("updated", ""); d.setdefault("new_at", ""); d.setdefault("checked", "")
    d.setdefault("alerts", []); d.setdefault("news", []); d.setdefault("quotes", {}); d.setdefault("started", {})
    d.pop("watches", None)   # 旧形式(監視の設定を data.json に持っていた)。いまは watches.json
    return d


def save(d):
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def lock(wait):
    """collect と --fast が同時に data.json を書かないようにする。取れなければ None"""
    import msvcrt
    f = open(ROOT / ".zettai.lock", "a+")
    for _ in range(wait + 1):
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return f
        except OSError:
            time.sleep(1)
    return None


def collect(a):
    lk = lock(0 if a.fast else 120)
    if not lk:
        print("別の収集が動いているので今回は見送る")
        return
    if not a.no_pull and not a.fast:
        git("pull", "--rebase", "--autostash")
    watches = json.loads(WATCHES.read_text(encoding="utf-8"))["watches"]
    d = load()
    before = json.dumps({k: d[k] for k in ("news", "quotes", "started", "new_at")}, ensure_ascii=False, sort_keys=True)
    now = dt.datetime.now(JST)
    nowiso = now.isoformat(timespec="minutes")
    by_id = {(n["watch"], n["id"]): n for n in d["news"]}
    seen_story = {(n["watch"], story_key(n["title"])) for n in d["news"]}
    fresh_hits, errors = [], []
    for w in watches:
        first = w["id"] not in d["started"]
        if a.fast and (first or not w.get("kaiji_rules")):
            continue
        got = {}
        for q in [] if a.fast else w.get("queries") or [w["name"]]:
            try:
                for it in google_news(q):
                    got.setdefault(hashlib.sha1(it["url"].encode()).hexdigest()[:12], it)
            except Exception as e:   # 1つの語が取れなくても他は続ける
                errors.append(f"{w['name']}「{q}」: {e!r}")
        if w.get("code") and w.get("kaiji_rules"):
            try:
                for it in kaiji(w["code"]):
                    got[hashlib.sha1(it["url"].encode()).hexdigest()[:12]] = it
            except Exception as e:
                errors.append(f"{w['name']}「適時開示」: {e!r}")
        for nid, it in got.items():
            n = by_id.get((w["id"], nid))
            if n and it.get("kaiji"):
                continue                  # 開示は初めて見たときに1回だけ判定する(PDFを何度も取らない)
            hits = kaiji_hits(w, it) if it.get("kaiji") else match(w, it["title"], it["desc"])
            if n:
                n["hit"] = hits   # 条件を書き換えたら既存のニュースも判定し直す
                continue
            sk = story_key(it["title"])
            dup = (w["id"], sk) in seen_story and not it.get("kaiji")   # 開示は毎年同じ表題で出るので、表題の重なりで捨てない
            seen_story.add((w["id"], sk))
            if dup:
                continue
            n = {"watch": w["id"], "id": nid, "title": it["title"], "src": it["src"], "url": it["url"], "pub": it["pub"],
                 "found": nowiso, "hit": hits}
            old = bool(it.get("kaiji")) and it["pub"] < (now - dt.timedelta(days=30)).isoformat()
            if first or old:
                n["before"] = True   # 監視を始める前から出ていたもの。NEW・通知の対象外
            d["news"].append(n)
            by_id[(w["id"], nid)] = n
            if hits and w.get("codes"):          # 何社もまとめて見る監視。見出しに名前のある会社の時価総額・売買代金を付ける
                t = norm(it["title"]).replace(" ", "")
                c = next((c for name, c in w["codes"].items() if norm(name).replace(" ", "") in t), None)
                if c:
                    n["code"], n["quote"] = c, quote(c)
            if hits and not n.get("before"):
                fresh_hits.append((w, n))
        if first and not any(e.startswith(w["name"] + "「") for e in errors):
            d["started"][w["id"]] = nowiso
        if w.get("code") and not a.fast:
            d["quotes"][w["id"]] = quote(w["code"])
    ids = {w["id"] for w in watches}
    d["started"] = {k: v for k, v in d["started"].items() if k in ids}
    d["quotes"] = {k: v for k, v in d["quotes"].items() if k in ids}
    # ヒットは1年、ヒットでないものは監視ごとに新しい順 KEEP_PLAIN 件だけ残す
    cut = (now - dt.timedelta(days=KEEP_HIT_DAYS)).isoformat()
    d["news"].sort(key=lambda n: n["pub"] or n["found"], reverse=True)
    kept, plain = [], {}
    for n in d["news"]:
        if n["watch"] not in ids:
            continue
        if n["hit"]:
            if (n["pub"] or n["found"]) >= cut:
                kept.append(n)
        elif plain.setdefault(n["watch"], 0) < KEEP_PLAIN:
            plain[n["watch"]] += 1
            kept.append(n)
    d["news"] = kept
    if fresh_hits:
        d["new_at"] = now.strftime("%Y-%m-%dT%H:%M")
    changed = json.dumps({k: d[k] for k in ("news", "quotes", "started", "new_at")}, ensure_ascii=False, sort_keys=True) != before
    stale = not a.fast and (not d["checked"] or now - dt.datetime.fromisoformat(d["checked"]) >= CHECK_EVERY)
    if errors:
        print("取得できなかった語:\n  " + "\n  ".join(errors), file=sys.stderr)
    if changed or stale:
        d["checked"] = nowiso
        d["updated"] = now.date().isoformat()
        if not a.fast:
            d["errors"] = errors
        save(d)
    print(f"監視{len(watches)}件・ニュース{len(d['news'])}件・新しいヒット{len(fresh_hits)}件・{'書き込み' if changed or stale else '変化なし'}")
    if fresh_hits and not a.no_notify:
        msgs = []
        for w, n in fresh_hits:
            q = n.get("quote") or d["quotes"].get(w["id"])
            msgs.append(f"🔔 **ニュース監視：{w['name']}**{'(' + (n.get('code') or w['code']) + ')' if n.get('code') or w.get('code') else ''}\n"
                        f"{n['title']}({n['src']}・{n['pub'][5:16].replace('T', ' ')})\n"
                        f"当たった条件：{' / '.join(n['hit'])}\n"
                        + (quote_text(q) + "\n" if q else "") + f"<{n['url']}>")
        notify(msgs)
        print(f"Discordに{len(msgs)}件送った")
    if errors and not a.fast and len(errors) >= sum(len(w.get("queries") or [1]) for w in watches):
        sys.exit("すべての語で取得に失敗")


def add(a):
    if not a.no_push and git("pull", "--rebase", "--autostash").returncode:
        sys.exit("pull に失敗")
    watches = json.loads(WATCHES.read_text(encoding="utf-8"))["watches"]
    if not any(w["id"] == a.id for w in watches):
        sys.exit(f"監視が無い: {a.id}")
    dt.date.fromisoformat(a.date)
    if any(not u.startswith(("https://", "http://")) for u in a.src):
        sys.exit("--src は http(s) のアドレスだけ")
    d = load()
    now = dt.datetime.now(JST)
    if any(x["watch"] == a.id and x["title"] == a.title for x in d["alerts"]):
        sys.exit("同じお知らせが既にある。載せない")
    d["alerts"].insert(0, {"watch": a.id, "at": now.isoformat(timespec="minutes"), "date": a.date,
                           "status": a.status, "title": a.title, "detail": a.detail, "src": a.src})
    d["new_at"] = now.strftime("%Y-%m-%dT%H:%M")
    d["updated"] = now.date().isoformat()
    save(d)
    if a.no_push:
        return
    git("add", str(OUT.relative_to(ROOT)))
    git("commit", "-m", f"news-watch: add alert {a.id}")
    for _ in range(3):
        if git("push").returncode == 0:
            print("pushed")
            return
        git("pull", "--rebase", "--autostash")
    sys.exit("push に失敗")


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("collect")
    p.add_argument("--fast", action="store_true"); p.add_argument("--no-notify", action="store_true"); p.add_argument("--no-pull", action="store_true")
    p = sub.add_parser("add"); p.add_argument("id")
    p.add_argument("--title", required=True); p.add_argument("--detail", required=True)
    p.add_argument("--status", required=True, choices=["正式発表", "報道・未確定"])
    p.add_argument("--date", required=True); p.add_argument("--src", nargs="+", required=True)
    p.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    collect(a) if a.cmd == "collect" else add(a)


if __name__ == "__main__":
    main()
