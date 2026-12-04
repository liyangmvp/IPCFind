# -*- coding: utf-8 -*-
"""修复名称坏损的记录（空名称 / 只有修订标签 / 以标点开头的续行碎片）。

原因：PDF 里少数条目（多为"小类标题 + 小类索引"或带长附注的大组）的号码被垂直居中，
号码行的 y 落在名称块中部甚至底部，按"号码行往下取续行"就只捡到尾巴。

策略（按优先级）：
 1) 交叉填补：用另一版本同一号码的名称（先截掉"小类索引"段落）——两版内容基本一致，
    另一版排版正常，这是最可靠的来源；
 2) 同页向上回溯：取号码行上方连续名称列行（排除页眉页脚），必须含汉字才接受；
 3) 都不行 → 丢弃该条（空名/纯标签没有检索价值）。

用法：python fix_names.py [--apply]
"""
import json
import os
import re
import sys

import pymupdf

SRC = os.path.dirname(os.path.abspath(__file__))
PDF26 = r"D:\工作\数据\IPC\202601版\IPC2026.01-{p}部.pdf"
PDF25 = r"D:\工作\数据\IPC\202501版\2025.01版IPC分类表-{p}部.pdf"
PARTS = "ABCDEFGH"
PITCH = {"2026": 13.6, "2025": 15.6}
CODE_RE = re.compile(r"^[A-H]\d{2}([A-Z]\d+/\d+|[A-Z])?$|^[A-H]$")
PUNCT = "、，；：。)]）("
TAG_ONLY = re.compile(r"^(\[[\d. ]+\]\s*)+$")
HAN = re.compile(r"[\u4e00-\u9fff]")


def is_bad(name):
    s = (name or "").strip()
    if not s:
        return True
    if TAG_ONLY.match(s):
        return True
    if s in "。，、；：":
        return True
    if s[0] in PUNCT and not HAN.search(s):
        return True
    if not HAN.search(s) and not re.search(r"[A-Za-z]{4,}", s):
        return True          # 纯号码/符号碎片，例如 "A21D17/00)[2006.01]"
    return False


def clean(name):
    """截掉"小类索引"段落，清掉多余空白"""
    s = re.split(r"\n?小类索引", (name or "").strip())[0].strip()
    return s


def page_lines(pdf, page):
    doc = pymupdf.open(pdf)
    if page < 1 or page > len(doc):
        return []
    pg = doc[page - 1]
    out = []
    for b in pg.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            t = "".join(s["text"] for s in l["spans"]).strip()
            y = round(l["bbox"][1], 1)
            x = round(l["bbox"][0], 1)
            if t and 50 < y < 795:          # 去掉页眉、页脚
                out.append((y, x, t))
    return out


def repair_upward(pdf, page, ipc, pitch):
    lines = page_lines(pdf, page)
    if not lines:
        return None
    code_lines = [(y, x, t) for y, x, t in lines if CODE_RE.match(t)]
    if not code_lines:
        return None
    x0 = min(x for _, x, _ in code_lines)
    me = [y for y, x, t in code_lines if t == ipc]
    if not me:
        return None
    y0 = me[0]
    prev = [y for y, _, _ in code_lines if y < y0 - 1]
    lo = max(prev) if prev else y0 - pitch * 12

    rows = sorted((y, t) for y, x, t in lines if x > x0 + 80 and lo + 0.1 < y <= y0 + pitch * 0.6)
    # 从最靠近号码行的行往上，取间距连续的一段
    keep = []
    anchor = y0
    for y, t in reversed(rows):
        if anchor - y > pitch * 1.6 and keep:
            break
        keep.append(t)
        anchor = y
    name = clean("\n".join(reversed(keep)))
    if not HAN.search(name):
        return None
    if name.startswith(("[", "]", ")", "）")) and len(name) < 12:
        return None
    return name or None


def catalog_pages(pdf, limit=14):
    """开头的目录页：页面上有"目录"字样，或有一长串点线引导"""
    doc = pymupdf.open(pdf)
    pages = set()
    for pno in range(1, min(limit, len(doc)) + 1):
        txt = doc[pno - 1].get_text()
        if "目录" in txt or re.search(r"\.{12,}", txt):
            pages.add(pno)
    return pages


def main(apply=False):
    stats = {"cross": 0, "repair": 0, "dropped": 0}
    catalogs = {}
    for tag in ("2026", "2025"):
        for part in PARTS:
            catalogs[(tag, part)] = catalog_pages((PDF26 if tag == "2026" else PDF25).format(p=part))
    for k in sorted(catalogs):
        print(f"  catalog {k}: {sorted(catalogs[k])}")
    data = {}
    for tag in ("2026", "2025"):
        for part in PARTS:
            f = os.path.join(SRC, f"part_{part}_v5.json" if tag == "2026" else f"p2025_{part}.json")
            data[(tag, part)] = json.load(open(f, encoding="utf-8"))

    def other_names(tag, part):
        src = (("2025", part) if tag == "2026" else ("2026", part))
        return {r["ipc"]: clean(r["name"]) for r in data[src] if r["ipc"]}

    for tag in ("2026", "2025"):
        pdf_t = PDF26 if tag == "2026" else PDF25
        print(f"==== {tag}")
        for part in PARTS:
            recs = data[(tag, part)]
            other = other_names(tag, part)
            out, samples = [], []
            for r in recs:
                ipc, nm = r["ipc"], (r["name"] or "").strip()
                if not is_bad(nm) or not ipc:
                    out.append(r)
                    continue
                cat = catalogs[(tag, part)]
                if r["page"] in cat and (not nm or nm[0].isdigit() or nm[0] in PUNCT):
                    stats["dropped"] += 1        # 目录页派生记录
                    if len(samples) < 6:
                        samples.append(("catalog", ipc, r["page"], nm[:34], ""))
                    continue
                best = other.get(ipc)
                if best and not is_bad(best):
                    r = dict(r, name=best)
                    stats["cross"] += 1
                    if len(samples) < 6:
                        samples.append(("cross", ipc, r["page"], nm[:34], best[:64]))
                    out.append(r)
                    continue
                new = repair_upward(pdf_t.format(p=part), r["page"], ipc, PITCH[tag])
                if new and not is_bad(new):
                    r = dict(r, name=new)
                    stats["repair"] += 1
                    if len(samples) < 6:
                        samples.append(("repair", ipc, r["page"], nm[:34], new[:64]))
                    out.append(r)
                    continue
                stats["dropped"] += 1
                if len(samples) < 6:
                    samples.append(("drop", ipc, r["page"], nm[:34], ""))
            print(f"  {part}: {len(recs)} -> {len(out)}")
            for s in samples:
                print(f"     {s[0]:7} {s[1]:12} p{s[2]:<4} {s[3]!r} -> {s[4]!r}")
            if apply:
                data[(tag, part)] = out
    if apply:
        for tag in ("2026", "2025"):
            for part in PARTS:
                f = os.path.join(SRC, f"part_{part}_v5.json" if tag == "2026" else f"p2025_{part}.json")
                json.dump(data[(tag, part)], open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("summary", stats)


if __name__ == "__main__":
    main(apply="--apply" in sys.argv)
