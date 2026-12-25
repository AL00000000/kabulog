# -*- coding: utf-8 -*-
"""Claude の定時タスクが使う道具。

  python judge.py todo            まだ判定していない分を local/todo.txt に書き、件数を出す
  python judge.py merge FILE      判定の JSON を events.json に入れ、ページのデータを作り直して push する
JSON: {"sec": {"code|反応日": {"verdict": "該当|違う", "cost": "...", "profit": "...", "oneoff": "...", "why": "..."}},
       "ai":  {"code|反応日": {"say": "一言", "type": "使う|売る", "fin": {"sales": 会社全体の増減率か言葉, "op": 同じ},
                               "src": {"資料のID": [根拠のページ]}}}}   ai にはAIの成果が数字で分かる会社だけを入れる
"""
import datetime as dt
import json
import subprocess
import sys

import run

TODO = run.LOCAL / "todo.txt"
KEYS = run.LOCAL / "todo_ai_keys.json"


def todo():
    evs = run.load()
    L, keys = [], []
    mk = json.loads((run.OUT / "mkt.json").read_text(encoding="utf-8"))["m"]

    def cap(e):
        c, v = mk.get(e["code"], [None, None])
        return f"時価総額{'不明' if c is None else f'{c:,.0f}億円'}・売買代金{'不明' if v is None else f'{v:,.1f}億円'}(10日平均)"
    sec = [(k, e) for k, e in evs.items() if run.sec_todo(e) and not e.get("judge")]
    L.append(f"=== セキュリティの判定 {len(sec)}社 ===")
    for k, e in sec:
        p = e["px"]
        L.append(f"\n## {k} {e['name']} {cap(e)} 反応日の終値 {p['chg']:+}% ストップ安:{p['stop'] or 'なし'} 反応日の売買代金{p['val']}億円")
        for d in e["docs"]:
            L.append(f"  本文 local/{d.get('file')} | {d['title']} {d.get('pages')}ページ {d.get('err', '')} {d['url']}")
            L += [f"    p{q[0]} {q[1]}" for q in d.get("sec", [])]
    cap_of = lambda e: mk.get(e["code"], [None])[0]  # noqa: E731
    ai = [(k, e) for k, e in evs.items() if run.ai_n(e) and not e.get("ai_done") and (cap_of(e) or 0) > run.MIN_CAP]
    L.append(f"\n=== AIの成果の候補 {len(ai)}社（時価総額{run.MIN_CAP}億円超）===")
    for k, e in ai:
        L.append(f"\n## {k} {e['name']} {cap(e)}")
        for d in e["docs"]:
            L.append(f"  {d['kind']} ID{d['id']} | {d['title']} | 本文 local/{d.get('file')}")
            L += [f"    p{q[0]} {q[1]}" for q in d.get("ai", [])]
    # 前に紹介した会社のうち、その後の反応日に3%以上下げたもの（報告に書いたら merge で told になる）
    drop = [(k, e) for k, e in evs.items() if run.ai_drop(e) and not e.get("drop_told")]
    L.append(f"\n=== AIの成果があるのに下げた会社（新しい分）{len(drop)}社 ===")
    L += [f"{k} {e['name']} {cap(e)} 反応日の終値 {e['px']['chg']:+}% 会社全体 {e['ai_fin']} | {e['ai_say']}" for k, e in drop]
    keys = [k for k, _ in ai]
    TODO.write_text("\n".join(L), encoding="utf-8")
    KEYS.write_text(json.dumps(keys), encoding="utf-8")
    days = json.loads((run.OUT / "data.json").read_text(encoding="utf-8"))
    print(f"取り込みの最終更新 {days['updated']} / セキュリティ {len(sec)}社 / AIの成果の候補 {len(ai)}社 / 下げた会社 {len(drop)}社 → {TODO}")


def merge(path):
    js = json.loads(open(path, encoding="utf-8").read())
    evs = run.load()
    mk = json.loads((run.OUT / "mkt.json").read_text(encoding="utf-8"))["m"]
    for k, j in js.get("sec", {}).items():
        if j.get("verdict") not in ("該当", "違う"):
            raise SystemExit(f"verdict が不正: {k}")
        evs[k]["judge"] = j
    for k, j in js.get("ai", {}).items():
        if j.get("type") not in ("使う", "売る") or set(j.get("fin", {})) != {"sales", "op"} or not j.get("src"):
            raise SystemExit(f"type・fin・src が足りない: {k}")
        if set(j["src"]) - {d["id"] for d in evs[k]["docs"]}:
            raise SystemExit(f"src の資料IDが違う: {k}")
        if (mk.get(evs[k]["code"], [0])[0] or 0) <= run.MIN_CAP:
            raise SystemExit(f"時価総額が{run.MIN_CAP}億円以下: {k}")
        evs[k].update(ai_star=True, ai_say=j["say"], ai_type=j["type"], ai_fin=j["fin"], ai_src=j["src"])
    for k in json.loads(KEYS.read_text(encoding="utf-8")):
        evs[k]["ai_done"] = True
    for e in evs.values():
        if run.ai_drop(e):
            e["drop_told"] = True
    run.save(evs)
    run.publish(evs, dt.datetime.now(run.JST).isoformat(timespec="minutes"))
    if "--no-push" in sys.argv:
        return
    paths = ["docs/data_kessanread", "kessan_read/events.json"]
    g = lambda *a: subprocess.run(["git", "-C", str(run.ROOT), *a], capture_output=True, text=True, encoding="utf-8")  # noqa: E731
    g("add", *paths)
    print(g("commit", "-m", f"Judge earnings documents for {dt.date.today()}", "--", *paths).stdout.strip())
    for _ in range(3):
        r = g("push")
        if r.returncode == 0:
            print("push OK")
            return
        g("pull", "--rebase", "--autostash")
    raise SystemExit("push に失敗: " + r.stderr)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    todo() if sys.argv[1] == "todo" else merge(sys.argv[2])
