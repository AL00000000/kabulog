# -*- coding: utf-8 -*-
"""任天堂ダイレクトの「1日前(前営業日)」に muse から通知させるための予定表を書く(本人の依頼 2026-12-22)。

本人の言葉(原文ママ)：「任天堂ダイレクトの前日は通知をするようにミューズにスクリプトを作って」
本人が選んだ定義(2026-12-22):
  前日     … 検証の「1日前」＝当日の前営業日。当日＝発表前の最後の営業日
             (夜の配信はその日・朝の配信は前営業日・土日の配信は金曜)
  遅い告知 … 前日に間に合ったときだけ通知する(前日を過ぎて見つけた回は通知しない)
  対象     … 検証と同じ。全般・単独タイトル・ソフトメーカーラインナップ(Direct mini含む)。
             Indie World・Pokémon Presents・映画・ミュージアム・ニンテンドー・ワールドは除く
検証: C:\\Users\\yt\\nintendo-direct-study(2021-12〜2026-12の29回)

取得元(AIの運用案):
  1) 任天堂の更新情報RSS(日本時間の日時が題名に入る「◯◯ Direct」を◯月◯日◯時から配信)
  2) 英語版Wikipedia「Nintendo Direct」の一覧(米国の日付。日本時間は不明)
     米国の日付しか分からない回は、当日＝米国の日付以前の最後の営業日とする。
     夜の配信(日本は同じ日付)でも朝の配信(日本は翌日の朝)でも、こう置けば同じ日になる。
     日本の場中に配信される回だけは外れるが、過去5年に例が無い。
出力: docs/data_direct/direct_latest.json / .txt
  muse は notify_today の各回を通知する。found_at(初めて見つけた時刻)で、どの確認時刻に出すかを決める。
内容が変わったときと、日付が変わった最初の実行のときだけ書き換える(毎回の無駄なコミットを避ける)。
"""
import datetime as dt
import json
import re
import urllib.request
from pathlib import Path

import jpholiday

BASE = Path(__file__).parent
OUT = BASE / "docs" / "data_direct" / "direct_latest.json"
TXT = OUT.with_suffix(".txt")
JST = dt.timezone(dt.timedelta(hours=9))
RSS = "https://www.nintendo.co.jp/news/whatsnew.xml"
WIKI = "https://en.wikipedia.org/w/api.php?action=parse&page=Nintendo%20Direct&prop=wikitext&format=json"
UA = {"User-Agent": "kabulog-direct-notice/1.0 (https://al00000000.github.io/kabulog/)"}
STUDY = "過去5年29回の検証：1日前の下落15/29回（普段50%）、当日場中14/29、翌日20/29（平均-1.27%）"
# 対象にする英語版Wikipediaの行の色(Key 欄)。全般/E3/mini/単独タイトル/ソフトメーカー
WIKI_OK = {"#fff", "#ddd", "#fcc", "#fff9c6", "#ff6666"}
JP_NG = re.compile(r"Indie World|Pokémon Presents|ポケモン プレゼンツ|ムービー|ミュージアム|ニンテンドー・ワールド|Nintendo Live")
CLOSE = dt.time(15, 30)  # 東証の大引け(2024-11-05から)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read().decode("utf-8")


def is_bday(d):
    return d.weekday() < 5 and not jpholiday.is_holiday(d) and not (d.month == 12 and d.day == 31) \
        and not (d.month == 1 and d.day <= 3)


def prev_bday(d, inclusive=False):
    if not inclusive:
        d -= dt.timedelta(days=1)
    while not is_bday(d):
        d -= dt.timedelta(days=1)
    return d


def from_rss(today):
    out = []
    for title, link, pub in re.findall(r"<item><title>(.*?)</title><link>(.*?)</link><pubDate>(.*?)</pubDate>", get(RSS), re.S):
        title = re.sub(r"<!\[CDATA\[|\]\]>", "", title).strip()
        m = re.search(r"「([^」]*Direct[^」]*)」を(?:(\d{4})年)?(\d{1,2})月(\d{1,2})日(?:（.）)?(\d{1,2})時(?:(\d{1,2})分)?から", title)
        if not m or JP_NG.search(m.group(1)):
            continue
        y = int(m.group(2) or today.year)
        t = dt.datetime(y, int(m.group(3)), int(m.group(4)), int(m.group(5)), int(m.group(6) or 0), tzinfo=JST)
        if not m.group(2) and t.date() < today - dt.timedelta(days=60):
            t = t.replace(year=y + 1)
        out.append({"name": m.group(1), "jst": t.isoformat(timespec="minutes"), "us_date": None, "src": link})
    return out


def from_wiki(today):
    w = json.loads(get(WIKI))["parse"]["wikitext"]["*"]
    out = []
    for r in w.split("\n|-"):
        m = re.search(r'scope="row" style="background:(#\w+);"\s*\|\s*(.*)', r)
        d = re.search(r"\{\{dts\|([A-Za-z]+ \d+, \d{4})\}\}|\n\|\s*([A-Z][a-z]+ \d+, \d{4})\s*\n", r)
        if not m or not d or m.group(1) not in WIKI_OK:
            continue
        day = dt.datetime.strptime(d.group(1) or d.group(2), "%B %d, %Y").date()
        if day < today:
            continue
        lines = [l for l in r.split("\n") if re.match(r"\|\s*\S", l) and "dts" not in l and "<ref" not in l]
        cov = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", lines[0].lstrip("| ")).replace("''", "") if lines else ""
        kind = re.sub(r"\{\{ntsh\|\d+\}\}|\{\{font color\|\w+\||\}\}|''", "", m.group(2)).strip()
        name = kind if kind != "Nintendo Direct" or not cov or cov.startswith("Nintendo Switch") else f"{cov} Direct"
        out.append({"name": name, "jst": None, "us_date": day.isoformat(), "src": "https://en.wikipedia.org/wiki/Nintendo_Direct"})
    return out


def day0(ev):
    """当日＝発表前の最後の営業日"""
    if ev["jst"]:
        t = dt.datetime.fromisoformat(ev["jst"])
        return prev_bday(t.date(), inclusive=t.time() >= CLOSE)
    return prev_bday(dt.date.fromisoformat(ev["us_date"]), inclusive=True)


def main():
    now = dt.datetime.now(JST)
    today = now.date()
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    seen = {e["key"]: e["found_at"] for e in old.get("events", [])}
    evs, errors = [], []
    for f in (from_rss, from_wiki):
        try:
            evs += f(today)
        except Exception as e:  # 片方が落ちても、もう片方で続ける
            errors.append(f"{f.__name__}: {e}")
    # 同じ回をまとめる(日本の日時が分かる方を優先。米国の日付と日本の日付の差は1日以内)
    merged = []
    for e in sorted(evs, key=lambda e: e["jst"] is None):
        d = dt.date.fromisoformat(e["jst"][:10]) if e["jst"] else dt.date.fromisoformat(e["us_date"])
        if any(abs((x["_d"] - d).days) <= 1 and (e["jst"] is None) != (x["jst"] is None) for x in merged):
            continue
        e["_d"] = d
        merged.append(e)
    events = []
    for e in merged:
        d0 = day0(e)
        if (dt.date.fromisoformat(e["jst"][:10]) if e["jst"] else d0) < today:
            continue
        nd = prev_bday(d0)
        key = (e["jst"] or e["us_date"])[:10] + " " + e["name"]
        events.append({"key": key, "name": e["name"], "broadcast_jst": e["jst"], "broadcast_us_date": e["us_date"],
                       "day0": d0.isoformat(), "notify_date": nd.isoformat(),
                       "found_at": seen.get(key) or now.isoformat(timespec="minutes"),
                       "late": (seen.get(key) is None and nd < today), "src": e["src"]})
    events.sort(key=lambda e: e["day0"])
    # 前日に間に合ったものだけ(初めて見つけたのが前日の23:59より後なら通知しない)
    notify = [e for e in events if e["notify_date"] == today.isoformat() and e["found_at"][:10] <= e["notify_date"]]
    lines = []
    for e in notify:
        when = (f"{int(e['broadcast_jst'][5:7])}/{int(e['broadcast_jst'][8:10])} {e['broadcast_jst'][11:16]}（日本時間）"
                if e["broadcast_jst"] else f"米国 {e['broadcast_us_date']}（日本の時刻は未発表か不明）")
        d0 = dt.date.fromisoformat(e["day0"])
        lines.append(f"・{e['name']}：配信 {when}／当日（発表前の最後の営業日）は {d0.month}/{d0.day}")
    text = "\n".join(["【任天堂ダイレクト】明日（次の営業日）が当日です", *lines, STUDY,
                      "※値動きの予想ではなく、過去の実測です"]) if notify else "【任天堂ダイレクト】今日は通知なし"
    out = {"date": today.isoformat(), "generated": now.isoformat(timespec="minutes"), "notify_today": notify,
           "events": events, "text": text, "errors": errors}
    same = old and {k: old.get(k) for k in ("date", "notify_today", "events", "text", "errors")} == \
        {k: out[k] for k in ("date", "notify_today", "events", "text", "errors")}
    if same:
        print("direct_latest: 変更なし", flush=True)
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    TXT.write_text(f"{today.isoformat()}\n{text}\n", encoding="utf-8")
    print(f"direct_latest: 予定 {len(events)}件 / 今日の通知 {len(notify)}件 / 取得失敗 {errors}", flush=True)


if __name__ == "__main__":
    main()
