# -*- coding: utf-8 -*-
"""IPC 2026.01 分类表通用解析器：列位置自动识别，支持分部处理"""
import re, json, os, collections
import pymupdf

DATE_ONLY = re.compile(r"^[\[〔(（].*[\]〕)）]$")
CODE_RE = re.compile(r"^(?:[A-H]|[A-H]\d{2}|[A-H]\d{2}[A-Z]|[A-H]\d{2}[A-Z]\d+/[0-9]{2,6})$")
PURE_DOTS = re.compile(r"\.{1,10}$")


def detect_columns(pdf_path):
    doc = pymupdf.open(pdf_path)
    code_x = collections.Counter()
    name_x = collections.Counter()
    dot_x = collections.Counter()
    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            for l in b.get("lines", []):
                for s in l["spans"]:
                    t = s["text"].strip()
                    if not t or len(t) < 4:
                        continue
                    x0 = round(s["bbox"][0], 1)
                    if PURE_DOTS.fullmatch(t):
                        dot_x[x0] += 1
                    elif "/" in t and re.match(r"^[A-H]\d", t):
                        code_x[x0] += 1
                    elif not re.match(r"^[A-H]\d\d[A-Z]?", t):
                        name_x[x0] += 1
    # 去掉页眉位置（名称列顶部居中标题）影响：取出现次数最多的
    cx = code_x.most_common(1)[0][0]
    nx = name_x.most_common(1)[0][0]
    dx = dot_x.most_common(1)[0][0] if dot_x else (cx + nx) / 2
    return {"code_x": cx, "dot_x": dx, "name_x": nx,
            "mid1": (cx + dx) / 2, "mid2": (dx + nx) / 2,
            "top_y": 45.0, "bottom_y": 800.0, "full_w": nx + 300}


def collect_lines(pdf_path, cols=None, patches=None):
    cols = cols or detect_columns(pdf_path)
    patches = patches or {}
    mid1, mid2 = cols["mid1"], cols["mid2"]
    doc = pymupdf.open(pdf_path)
    out = []
    for pno, page in enumerate(doc, start=1):
        spans = []
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if not s["text"].strip():
                        continue
                    x0, y0, x1, _ = s["bbox"]
                    if y0 < cols["top_y"] or y0 > cols["bottom_y"]:
                        continue
                    spans.append((round(y0, 1), round(x0, 1), round(x1, 1), s["text"]))
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 1:
                continue
            r = pymupdf.Rect(b["bbox"])
            if not (6 < r.height < 40) or r.y0 < cols["top_y"] or r.y0 > cols["bottom_y"]:
                continue
            key = (pno, int(round(r.y0)))
            if key in patches:
                spans.append((round(r.y0, 1), cols["name_x"], round(r.x1, 1), patches[key]))
        spans.sort(key=lambda t: (t[0], t[1]))
        rows = []
        for y, x0, x1, t in spans:
            if rows and abs(y - rows[-1]["y"]) < 1.2:
                rows[-1]["parts"].append((x0, x1, t))
            else:
                rows.append({"y": y, "parts": [(x0, x1, t)]})
        for r in rows:
            parts = sorted(r["parts"])
            code = "".join(t for x0, x1, t in parts if x0 < mid1).strip()
            dots = "".join(t for x0, x1, t in parts if mid1 <= x0 < mid2).strip()
            name = "".join(t for x0, x1, t in parts if x0 >= mid2).strip()
            right = max([x1 for x0, x1, t in parts if x0 >= mid2] + [0])
            out.append({"page": pno, "y": r["y"], "code": code, "point": dots,
                        "name": name, "right": right})
    return out


def join_block(pieces, full_w):
    s = ""
    for text, right in pieces:
        if not s:
            s = text
        elif right > full_w:
            s += text
        else:
            s += "\n" + text
    return s.strip()


def dedupe_lines(name):
    lines, out = name.split("\n"), []
    for ln in lines:
        if out and ln == out[-1]:
            continue
        out.append(ln)
    return "\n".join(out)


def parse(lines, full_w):
    recs, pending = [], []
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        if ln["code"]:
            name = join_block(pending + [(ln["name"], ln["right"]), ], full_w) if (pending or ln["name"]) else ""
            rec = {"ipc": ln["code"], "point": ln["point"], "name": name, "page": ln["page"]}
            recs.append(rec)
            pending = []
            i += 1
            while i < n and not lines[i]["code"] and DATE_ONLY.match(lines[i]["name"]):
                rec["name"] = join_block([(rec["name"], 0), (lines[i]["name"], lines[i]["right"])], full_w)
                i += 1
        else:
            if not pending and ln["name"].rstrip().endswith("]") and not DATE_ONLY.match(ln["name"]):
                recs.append({"ipc": "", "point": "", "name": ln["name"], "page": ln["page"]})
            else:
                pending.append((ln["name"], ln["right"]))
            i += 1
    if pending:
        recs.append({"ipc": "", "point": "", "name": join_block(pending, full_w), "page": -1})
    for r in recs:
        r["name"] = dedupe_lines(r["name"])
    return recs


def diagnose(recs):
    codes = [r for r in recs if r["ipc"]]
    d = {"records": len(recs), "codes": len(codes), "headings": len(recs) - len(codes),
         "empty_name": sum(1 for r in recs if not r["name"]),
         "bad_code": [r["ipc"] for r in codes if not CODE_RE.match(r["ipc"])][:10],
         "dotset": sorted({r["point"] for r in codes})[:12]}
    d["dup"] = [k for k, v in collections.Counter(r["ipc"] for r in codes).items() if v > 1][:10]
    d["unclosed_count"] = sum(1 for r in codes if not r["name"].rstrip().endswith("]"))
    bad = 0
    last = {}
    for r in codes:
        k = len(r["point"])
        if k > 0:
            p = last.get(k - 1)
            if p is None or p["ipc"].split("/")[0] != r["ipc"].split("/")[0]:
                bad += 1
        last[k] = r
        for lv in range(k + 1, 9):
            last.pop(lv, None)
    d["level_bad"] = bad
    return d


def image_lines(pdf_path):
    doc = pymupdf.open(pdf_path)
    items = []
    for pno, page in enumerate(doc, start=1):
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 1:
                continue
            r = pymupdf.Rect(b["bbox"])
            if 6 < r.height < 40 and 45 < r.y0 < 800:
                items.append({"page": pno, "y": int(round(r.y0)), "rect": [round(v, 1) for v in r]})
    return sorted(items, key=lambda it: (it["page"], it["y"]))


def load_patches(json_path):
    if not os.path.exists(json_path):
        return {}
    data = json.load(open(json_path, encoding="utf-8"))
    return {(it["page"], int(round(it["y"]))): it["text"] for it in data if it.get("text")}


def dump_image_sheet(pdf_path, items, out_png, per_sheet=18):
    doc = pymupdf.open(pdf_path)
    W, HROW, PAD = 430, 30, 4
    sheets = []
    for start in range(0, len(items), per_sheet):
        chunk = items[start:start + per_sheet]
        out = pymupdf.open()
        page = out.new_page(width=W + 70, height=len(chunk) * (HROW + PAD) + PAD)
        y = PAD
        for it in chunk:
            src = doc[it["page"] - 1]
            pix = src.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=pymupdf.Rect(it["rect"]))
            tmp = f"_t{it['page']}_{it['y']}.png"
            pix.save(tmp)
            page.insert_image(pymupdf.Rect(60, y, 60 + min(pix.width * 0.5, W), y + HROW), filename=tmp)
            page.insert_text((3, y + 14), f"p{it['page']} y{it['y']}", fontsize=7)
            y += HROW + PAD
        path = out_png.replace(".png", f"_{start // per_sheet + 1}.png")
        out[0].get_pixmap(matrix=pymupdf.Matrix(3, 3)).save(path)
        sheets.append(path)
    return sheets
