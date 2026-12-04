# -*- coding: utf-8 -*-
"""为 2025 的每个部挑选最优版式参数：与 2026 的号码-名称一致率最高者胜"""
import json, sys
import ipcparse2025 as m


def norm(s):
    return "".join((s or "").split())


def score(recs, ref):
    ta = {r["ipc"]: r for r in recs if r["ipc"] and "/" in r["ipc"]}
    same = sum(1 for k, v in ta.items() if k in ref and norm(v["name"]) == norm(ref[k]))
    return same / max(1, len(ta)), len(ta)


parts = sys.argv[1:] or list("ABCDEFGH")
for part in parts:
    ref = {r["ipc"]: r["name"] for r in
           json.load(open(f"part_{part}_v5.json", encoding="utf-8"))
           if r["ipc"] and "/" in r["ipc"]}
    best = None
    for mode in ("after", "center", "bottom"):
        cols, recs, pitch, npages = m.run(part, mode)
        rate, total = score(recs, ref)
        print(f"  {part} {mode:<7} agree {rate * 100:5.1f}%  codes {total}")
        if best is None or rate > best[1]:
            best = (mode, rate, recs)
    print(f"  {part} => best {best[0]} {best[1] * 100:.1f}%")
    json.dump(best[2], open(f"p2025_{part}.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
