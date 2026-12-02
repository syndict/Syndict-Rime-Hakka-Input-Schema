#!/usr/bin/env python3
"""由 gen.py 的資料產生可自行調鍵位的 keyboard_editor.html。"""
import importlib.util
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gen", HERE / "gen.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

_, rows = g.load_inputs()
ini_w, fin_w = g.load_weights(rows)
keymap = json.loads((HERE / "keymap.json").read_text(encoding="utf-8"))

left, right = [], []
for row in keymap["rows"][:4]:
    left += [c["label"] for c in row["left"]] + [None] * (5 - len(row["left"]))
    right += [c["label"] for c in row["right"]] + [None] * (6 - len(row["right"]))
assert len(left) == 20 and len(right) == 24

counts = Counter()
for row in rows:
    syls = g.parse_pinyin(row[3]) if len(row) > 3 else None
    if not syls:
        continue
    for syl in syls:
        counts[g.toneless(syl)] += 1

data = {
    "schema": g.SCHEMA_ID,
    "encoding": keymap["encoding"],
    "initials": [[i, ini_w.get(i, 0)] for i in g.INITIALS],
    "finals": [[f, fin_w.get(f, 0)] for f in g.FINALS],
    "finalCounts": {f: fin_w.get(f, 0) for f in g.FINALS},
    "finalEventCounts": dict(g.final_event_weights(rows)),
    "iniTotal": sum(len(g.parse_pinyin(r[3]) or []) for r in rows if len(r) > 3),
    "layout": {"left": left, "right": right},
    "widths": keymap.get("widths", {}),
    "gaps": {int(r): v for r, v in keymap.get("gaps", {}).items()},
    "align": {"i": "l", "u": "r"},
}
tpl = (HERE / "keyboard_editor.tpl.html").read_text(encoding="utf-8")
out = tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
(HERE / "keyboard_editor.html").write_text(out, encoding="utf-8")
print("keyboard_editor.html", len(out), "bytes")
