# -*- coding: utf-8 -*-
"""IPC 2025.01 解析：复用 2026.01 的 v5 解析内核，只替换 PDF 路径与版式参数"""
import os, re, sys, json
import pymupdf
import ipcparse5 as p5
import ipcparse2 as base

BASE = r"D:\工作\数据\IPC\202501版"
PDF_TMPL = "2025.01版IPC分类表-{part}部.pdf"

# 2025 版版面：A/B 部页脚页码在 y=772.2，C-H 部在 y=762.8，正文最低到 756.6。
# bottom_y 压到 759.5 可以切掉页码，又不会误伤正文最后一行。
BOTTOM_Y = 759.5
DOT_LEADER = re.compile(r"\.{8,}")


def catalog_pages(pdf, limit=14):
    """开头的目录页：页面上有"目录"字样，或有一长串点线引导（>=12 个点）"""
    doc = pymupdf.open(pdf)
    pages = set()
    for pno in range(1, min(limit, len(doc)) + 1):
        txt = doc[pno - 1].get_text()
        if "目录" in txt or re.search(r"\.{12,}", txt):
            pages.add(pno)
    return pages


def clean_recs(recs):
    """剔除目录页的点线引导行、清掉名称里混入的目录条目"""
    out = []
    for r in recs:
        nm = r["name"] or ""
        if DOT_LEADER.search(nm):
            nm = "\n".join(l for l in nm.split("\n") if not DOT_LEADER.search(l)).strip()
            r["name"] = nm
        if not r["ipc"] and not nm:
            continue
        out.append(r)
    return out


def drop_catalog(recs, pages):
    """目录页上的无号码记录一律丢弃；同时去掉以类号开头的目录条目"""
    kept = []
    for r in recs:
        if r["page"] in pages and not r["ipc"]:
            continue
        if not r["ipc"] and re.match(r"^[A-H]\d{2}\s", (r["name"] or "").split("\n")[0]):
            continue
        kept.append(r)
    return kept


def run(part, mode="auto", patches_path=None):
    pdf = os.path.join(BASE, PDF_TMPL.format(part=part))
    cols = base.detect_columns(pdf)
    cols["bottom_y"] = BOTTOM_Y
    patches = base.load_patches(patches_path) if patches_path else {}
    pages = p5.page_rows(pdf, cols, patches)
    pitch = p5.pitch_of(pages)
    recs = p5.build(pages, cols["full_w"], mode, pitch, cols["name_x"])
    recs = drop_catalog(recs, catalog_pages(pdf))
    recs = clean_recs(recs)
    return cols, recs, pitch, len(pages)


if __name__ == "__main__":
    MODES = {"A": "bottom", "B": "bottom", "C": "center", "D": "center",
             "E": "auto", "F": "center", "G": "center", "H": "center"}
    for part in sys.argv[1:]:
        mode = MODES.get(part, "auto")
        cols, recs, pitch, npages = run(part, mode)
        d = base.diagnose(recs)
        print(part, mode, "pages", npages, "pitch", pitch)
        print("cols", json.dumps(cols, ensure_ascii=False))
        print(json.dumps(d, ensure_ascii=False))
        json.dump(recs, open(f"p2025_{part}.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
