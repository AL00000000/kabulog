"""きっかけ(why)を毎日付けるための道具。アプリの定時タスク(Claude)が使う。

  python why_tool.py todo --live    11:00の暫定(live.json)で、まだ why が無い銘柄を local/why_todo.txt に書く
  python why_tool.py todo --close   今日の確定分(反応日が今日の+10%)と、+20%達成(判定待ちで終値が一度でも+20%以上を含む)なのに why が無い銘柄。
                                    資料をまだ集めていなければ集める(今日の分は後から出た資料も拾うため取り直す)
  python why_tool.py merge FILE --live|--close
                                    Claudeが書いた JSON(キー code|YYYY-MM-DD、why_prompt.md の形)を cache/materials.json に入れ、
                                    通知文(live_latest.txt か latest.txt)にきっかけを書き足し、ページを作り直して git push する

読み比べの指示は local/why_prompt.md。資料は local/materials/{code}_{反応日}/ と local/materials/_prev/。
"""
import json
import subprocess
import sys
from pathlib import Path

import build
import collect_materials as cm
import daily
import live

HERE = Path(__file__).parent
REPO = HERE.parent
MP = cm.CACHE / "materials.json"
OUTD = daily.OUTD
TODO = HERE / "local" / "why_todo.txt"


def load(p: Path, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def line(k, name, extra, ann, title):
    return f"{k}|{name}|{extra}|決算 {ann} {title}|NEW"


def todo(mode: str):
    mats = load(MP, {})
    out = []
    if mode == "live":
        js = load(OUTD / "live.json", {})
        for h in js.get("hits", []):
            k = f"{h['code']}|{h['react']}"
            if not mats.get(k, {}).get("why"):
                out.append(line(k, h["name"], f"①暫定{h['r1']:+.1f}%（{h['time']}時点）", h["ann"], h["title"]))
    else:
        data = load(OUTD / "data.json", {"rows": []})
        last = data.get("last_bar")
        rows = [r for r in data["rows"] if (r["react"] == last) or ((r["status"] == "達成" or (r["status"] == "判定待ち" and (r.get("maxr") or 0) >= 20)) and not mats.get(f"{r['code']}|{r['react']}", {}).get("why"))]
        for r in rows:
            k = f"{r['code']}|{r['react']}"
            m = mats.get(k, {})
            folder = cm.MAT / f"{r['code']}_{r['react'].replace('-', '')}"
            if r["react"] == last or not folder.exists():
                try:
                    info = cm.collect(r)
                    m = mats.setdefault(k, {})
                    old = len(m.get("docs") or [])
                    m["docs"] = [[t[:40], u] for t, u in info["docs"] if not build.is_tanshin(t)]
                    m["logmi"] = [[f"{hd}開催", u] for t, u, hd in info["logmi"]]
                    if m.get("why") and len(m["docs"]) > old:
                        m["prov"] = True          # 暫定のあとに資料が増えた → 読み直す
                except Exception as e:  # noqa: BLE001
                    print("資料の取得に失敗", k, e)
            if not m.get("why") or m.get("prov"):
                tag = "NEW" if not m.get("why") else f"ADD(既存のwhy: {m['why']})"
                out.append(f"{k}|{r['name']}|①{r['r1']:+.1f}%|②{r['r2']}%|決算 {r['ann']} {r['title']}|{tag}")
        MP.write_text(json.dumps(mats, ensure_ascii=False, indent=1), encoding="utf-8")
    TODO.write_text("\n".join(out) + ("\n" if out else ""), encoding="utf-8")
    if mode == "close" and not out:
        # 読む対象が無い日も、今日の確定分(11:00に読んだもの)を通知文に入れて「きっかけ済み」にする
        lj = load(OUTD / "latest.json", {})
        data = load(OUTD / "data.json", {"rows": []})
        if lj.get("date") and lj.get("hits") and not lj.get("why_done"):
            build.main()
            hits = [r for r in data["rows"] if r["react"] == lj["date"]]
            daily.write_latest(lj["date"], hits, lj.get("error"), mats)
            if "--nopush" not in sys.argv:
                push("Earnings-jump: catalysts in notice")
    print(len(out), "件", TODO)
    for x in out:
        print(x)


def merge(path: str, mode: str):
    mats = load(MP, {})
    new = json.loads(Path(path).read_text(encoding="utf-8"))
    for k, v in new.items():
        e = mats.setdefault(k, {})
        for f in ("good", "points", "why", "kind", "evidence", "rev", "targets", "ai_dc", "backlog", "note"):
            e[f] = v.get(f)
        e["conf"] = v.get("confidence") or v.get("conf")
        if mode == "live":
            e["prov"] = True
        else:
            e.pop("prov", None)
    MP.write_text(json.dumps(mats, ensure_ascii=False, indent=1), encoding="utf-8")
    build.main()          # ページの materials を入れ直す
    if mode == "live":
        js = load(OUTD / "live.json", {})
        text = live.text_of(js, mats)
        (OUTD / "live_latest.txt").write_text(text + "\n", encoding="utf-8")
        lj = load(OUTD / "live_latest.json", {})
        lj.update(text=text, why_done=True)
        (OUTD / "live_latest.json").write_text(json.dumps(lj, ensure_ascii=False, indent=1), encoding="utf-8")
        print(text)
    else:
        lj = load(OUTD / "latest.json", {})
        if lj.get("date"):
            data = load(OUTD / "data.json", {"rows": []})
            hits = [r for r in data["rows"] if r["react"] == lj["date"]]
            daily.write_latest(lj["date"], hits, lj.get("error"), mats)
    if "--nopush" not in sys.argv:
        push(f"Earnings-jump: catalysts ({mode})")


def push(msg: str):
    paths = ["docs/data_kessanjump", "kessan_jump/cache/materials.json", "kessan_jump/cache/events_extra.json", "kessan_jump/cache/ir"]
    g = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, encoding="utf-8")  # noqa: E731
    g("add", *paths)
    r = g("commit", "-m", msg + "\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    print(r.stdout.strip() or r.stderr.strip())
    for k in range(3):
        r = g("push")
        if r.returncode == 0:
            print("push ok")
            return
        g("pull", "--rebase", "--autostash")
    print("push 失敗", r.stderr)


if __name__ == "__main__":
    cmd = sys.argv[1]
    mode = "live" if "--live" in sys.argv else "close"
    if cmd == "todo":
        todo(mode)
    elif cmd == "merge":
        merge(sys.argv[2], mode)
