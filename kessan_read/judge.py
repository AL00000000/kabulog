# -*- coding: utf-8 -*-
"""Claude の定時タスクが使う道具。

  python judge.py todo            まだ判定していない分を local/todo.txt に書き、件数を出す
  python judge.py merge FILE      判定の JSON を events.json に入れ、ページのデータを作り直して push する
JSON: {"sec": {"code|反応日": {"verdict": "該当|違う", "cost": "...", "profit": "...", "oneoff": "...", "why": "..."}},
       "ai":  {"code|反応日": {"say": "一言", "type": "使う|売る", "fin": {"sales": 会社全体の増減率か言葉, "op": 同じ},
                               "src": {"資料のID": [根拠のページ]},
                               "conv": [[項目, 中身, "資料|計算|試算"], …], "ref": [[資料名, URL, ページ], …]}}}   conv は利益への換算。ai にはAIの成果が数字で分かる会社だけを入れる
       "st":  {"code|反応日": {"diff": "同業と何が違うか", "num": "根拠の数字", "peer": "同業の数字", "caution": "注意点",
                               "src": {"資料のID": [根拠のページ]}}}}   st には構造の違いが理由と数字で分かる会社だけを入れる
       "off": {"code|反応日": "外す理由"}}   一度載せた会社を外す（利益につながらないと分かったとき）
       "neage": {"code|反応日": {"verdict": "候補|違う", "why": …}}, "neage_up": {"code>code|反応日": {"state": "まだ|言及|決定", "text": …}}   サイゼリヤ型。todo に出た全件に答える（neage.py）
       "prof": {"code": {"what": "何の会社か", "earn": "売上と利益の柱", "src": [[資料名, URL, ページ], …]}}   個別ページの事業紹介。紹介がまだ無い会社だけ書く
"""
import datetime as dt
import json
import subprocess
import sys

import neage
import run

TODO = run.LOCAL / "todo.txt"
PROF = run.ROOT / "docs" / "data_stock" / "profile.json"      # 個別ページの事業紹介
KEYS = run.LOCAL / "todo_ai_keys.json"
ST_KEYS = run.LOCAL / "todo_st_ids.json"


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
    st = [(k, e, [d for d in e["docs"] if d.get("st_n") and not d.get("st_done")]) for k, e in evs.items()]
    st = [x for x in st if x[2]]
    L.append(f"\n=== 同業と儲け方の構造が違う会社の候補 {len(st)}社 ===")
    for k, e, ds in st:
        L.append(f"\n## {k} {e['name']} {cap(e)}" + ("（紹介済み）" if e.get("st") else ""))
        for d in ds:
            L.append(f"  {d['kind']} ID{d['id']} | {d['title']} | 本文 local/{d.get('file')} | {d['url']}")
            L += [f"    p{q[0]} {q[1]}" for q in d["st"]]
    ng = neage.load()
    nl, n_ng, n_up = neage.todo_lines(ng, cap)
    L += nl
    ST_KEYS.write_text(json.dumps([d["id"] for *_, ds in st for d in ds]), encoding="utf-8")
    keys = [k for k, _ in ai]
    TODO.write_text("\n".join(L), encoding="utf-8")
    KEYS.write_text(json.dumps(keys), encoding="utf-8")
    days = json.loads((run.OUT / "data.json").read_text(encoding="utf-8"))
    print(f"取り込みの最終更新 {days['updated']} / セキュリティ {len(sec)}社 / AIの成果の候補 {len(ai)}社 / 下げた会社 {len(drop)}社 / 構造の違いの候補 {len(st)}社 / サイゼリヤ型の判定 {n_ng}件・続報 {n_up}件 → {TODO}")


def link_ok(xs):
    return isinstance(xs, list) and all(len(x) == 3 and str(x[1]).startswith("https://") for x in xs)


def check_conv(k, j):
    """AIの成果を利益まで落とし込んだ換算（本人の指示 2026-12-30）。どの数字が資料のままで、どれが試算かを分ける"""
    c = j.get("conv") or []
    if not c or any(len(x) != 3 or x[2] not in ("資料", "計算", "試算") or not x[1] for x in c):
        raise SystemExit(f"conv は [項目, 中身, 資料|計算|試算] の並び: {k}")
    need = {"利益への効き", "人件費"} if j["type"] == "使う" else {"利益への効き", "売上に占める割合"}
    if need - {x[0] for x in c}:
        raise SystemExit(f"conv に足りない項目 {need - {x[0] for x in c}}: {k}")
    if not link_ok(j.get("ref", [])):
        raise SystemExit(f"ref は [資料名, https のURL, ページ] の並び: {k}")


def merge(path):
    js = json.loads(open(path, encoding="utf-8").read())
    evs = run.load()
    neage.merge(js, "--part" not in sys.argv)     # 1件でも答えが抜けていれば、ここで止まる（漏れを防ぐ）
    if "--part" in sys.argv:                      # 分けて入れるとき。サイゼリヤ型だけを保存して終わる
        return
    prof = json.loads(PROF.read_text(encoding="utf-8")) if PROF.exists() else {}
    for c, j in js.get("prof", {}).items():
        if set(j) != {"what", "earn", "src"} or not all(j.values()) or not link_ok(j["src"]):
            raise SystemExit(f"prof は what・earn・src をすべて書く: {c}")
        prof[c] = dict(j, date=dt.date.today().isoformat())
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
        check_conv(k, j)
        evs[k].update(ai_star=True, ai_say=j["say"], ai_type=j["type"], ai_fin=j["fin"], ai_src=j["src"],
                      ai_conv=j["conv"], ai_ref=j.get("ref", []))
    for k, why in js.get("off", {}).items():
        evs[k].update(ai_star=False, ai_off=why)
    for k, j in js.get("st", {}).items():
        if set(j) != {"diff", "num", "peer", "caution", "src"} or not all(j.values()):
            raise SystemExit(f"diff・num・peer・caution・src をすべて書く: {k}")
        if set(j["src"]) - {d["id"] for d in evs[k]["docs"]}:
            raise SystemExit(f"src の資料IDが違う: {k}")
        evs[k]["st"] = j
    miss = [k for k in [*js.get("ai", {}), *js.get("st", {})]
            if evs[k]["code"] not in prof and not (run.ROOT / "docs" / "data_shoukai" / f"{evs[k]['code']}.json").exists()]
    if miss:
        raise SystemExit(f"個別ページの事業紹介（prof）が無い: {miss}")
    PROF.write_text(json.dumps(dict(sorted(prof.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    done = set(json.loads(ST_KEYS.read_text(encoding="utf-8"))) if ST_KEYS.exists() else set()
    for d in (d for e in evs.values() for d in e["docs"]):
        if d["id"] in done:
            d["st_done"] = True
    for k in json.loads(KEYS.read_text(encoding="utf-8")):
        evs[k]["ai_done"] = True
    for e in evs.values():
        if run.ai_drop(e):
            e["drop_told"] = True
    run.save(evs)
    run.publish(evs, dt.datetime.now(run.JST).isoformat(timespec="minutes"))
    if "--no-push" in sys.argv:
        return
    paths = ["docs/data_kessanread", "docs/data_stock/profile.json", "kessan_read/events.json", "kessan_read/neage.json", "docs/data_zettai/watches.json"]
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
