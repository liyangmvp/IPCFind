# -*- coding: utf-8 -*-
"""IPC 2026.01 解析 v5：支持"号码行垂直居中"版式 + 点列跟随名称行 + 清理 PDF 文字层垃圾"""
import re, json, sys, os, collections
import pymupdf
import ipcparse2 as base

DATE_ONLY = base.DATE_ONLY
CODE_FULL = re.compile(r"^(?:[A-H]|[A-H]\d{2}|[A-H]\d{2}[A-Z]|[A-H]\d{2}[A-Z]\d+/[0-9]{2,6})$")
JUNK = re.compile(r"</?span\b[^>]{0,12}>")


def clean(t):
    t = JUNK.sub("", t)
    return t.replace("\u00a0", " ").strip()


def page_rows(pdf, cols, patches):
    mid1, mid2 = cols["mid1"], cols["mid2"]
    doc = pymupdf.open(pdf)
    out = {}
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
        recs = []
        for r in rows:
            parts = sorted(r["parts"])
            code_parts, dot_parts, name_parts = [], [], []
            for x0, x1, t in parts:
                st = t.strip()
                if st and re.fullmatch(r"\.{1,12}", st):
                    dot_parts.append(t)
                elif x0 < cols["dot_x"] - 1 and re.fullmatch(r"[A-Z0-9/]+", st):
                    code_parts.append(t)
                else:
                    name_parts.append(t)
            code = clean("".join(code_parts))
            raw_code = code
            dots = "".join(dot_parts).strip()
            name = clean("".join(name_parts))
            right = max([x1 for x0, x1, t in parts if x0 >= cols["dot_x"]] + [0])
            if code and not CODE_FULL.match(code):
                name = clean("".join(t for _, _, t in parts))
                code, dots = "", ""
            elif code:
                # 名称列中若残留纯数字碎片（号码被拆成多个 span），并入号码
                m = re.match(r"^([0-9]{1,4})\s", name)
                if m:
                    cand = code + m.group(1)
                    if CODE_FULL.match(cand):
                        code = cand
                        name = name[m.end():]
            recs.append({"page": pno, "y": r["y"], "code": code, "point": dots,
                         "name": name, "right": right, "raw": raw_code,
                         "nx0": min([x0 for x0, x1, t in parts
                                     if x0 > cols["dot_x"] + 1] + [999])})
        # 号码折行：上方邻近行是完整号码，本行只剩数字碎片 → 合并到本行
        for i in range(1, len(recs)):
            cu = recs[i]
            if not (cu["raw"] and re.fullmatch(r"[0-9]{1,4}", cu["raw"])):
                continue
            for k in range(i - 1, max(i - 3, -1), -1):
                pv = recs[k]
                if cu["y"] - pv["y"] > 14.6:
                    break
                if pv.get("drop") or not pv["code"]:
                    continue
                if pv["name"]:
                    break
                if CODE_FULL.match(pv["code"] + cu["raw"]):
                    cu["code"] = pv["code"] + cu["raw"]
                    if cu["name"] == cu["raw"]:
                        cu["name"] = ""
                    pv["code"] = ""
                    pv["drop"] = True
                break
        out[pno] = [r for r in recs if not r.get("drop")]
    return out


def pitch_of(pages):
    gaps = collections.Counter()
    for rows in pages.values():
        for a, b in zip(rows, rows[1:]):
            g = round(b["y"] - a["y"], 1)
            if 8 <= g <= 18:
                gaps[g] += 1
    return gaps.most_common(1)[0][0] if gaps else 13.6


def page_mode(rows, pitch):
    """按页判断版式：出现"号码行上下 6.8pt 处有名称行"→ center；否则 bottom"""
    codes = [r for r in rows if r["code"]]
    if not codes:
        return "bottom"
    for r in codes:
        if any(0.5 < abs(z["y"] - r["y"]) < 6.9 and not z["code"] and z["name"].strip()
               for z in rows):
            return "center"
    return "bottom"


def build(pages, full_w, mode, pitch, name_x=130.0):
    recs, pending = [], []

    def is_note(row):
        return row.get("nx0", 999) < name_x - 6

    def flush_head():
        nonlocal pending
        if not pending:
            return
        txt = base.join_block([(p["name"], p["right"]) for p in pending], full_w)
        recs.append({"ipc": "", "point": "", "name": base.dedupe_lines(txt),
                     "page": pending[0]["page"]})
        pending = []

    for pno in sorted(pages):
        rows = pages[pno]
        pmode = mode if mode in ("bottom", "center", "after") else page_mode(rows, pitch)
        used = [False] * len(rows)
        i = 0
        while i < len(rows):
            r = rows[i]
            if used[i]:
                i += 1
                continue
            if not r["code"]:
                pending.append(r)
                i += 1
                continue

            # ---- 号码行 ----
            if pmode == "after":
                # 2025 版式：名称从号码行开始，续行落在下方整行距处
                if pending:
                    flush_head()
                idx = [i]
                j = i + 1
                while j < len(rows):
                    nxt = rows[j]
                    if nxt["code"]:
                        break
                    if nxt["y"] - rows[idx[-1]]["y"] > pitch * 1.35:
                        break
                    if is_note(nxt):
                        break
                    idx.append(j)
                    j += 1
            elif pmode == "bottom":
                idx = [i]
                if len(pending) >= 5:
                    txt = base.join_block([(p["name"], p["right"]) for p in pending], full_w)
                    recs.append({"ipc": "", "point": "", "name": base.dedupe_lines(txt),
                                 "page": pno})
                    pending = []
            else:
                def find(pos):
                    return [j for j in range(len(rows))
                            if abs(rows[j]["y"] - pos) < 1.6 and not used[j]
                            and not rows[j]["code"] and rows[j]["name"].strip()
                            and not is_note(rows[j])
                            and not rows[j]["name"].strip().startswith(("注释", "注意", "附注"))]

                inline = r["name"].strip()
                if inline and is_note(r):
                    recs.append({"ipc": "", "point": "", "name": inline, "page": pno})
                    inline = ""
                    rows[i]["name"] = ""
                idx = [i]
                best, top = 1, r["y"]
                for n in (2, 3, 4, 5, 6, 7):
                    t2 = r["y"] - (n - 1) / 2 * pitch
                    ok = True
                    for k in range(n):
                        if abs(t2 + k * pitch - r["y"]) < 1.6:
                            if not inline:
                                ok = False
                                break
                            continue
                        if not find(t2 + k * pitch):
                            ok = False
                            break
                    if not ok:
                        break
                    best, top = n, t2
                if best > 1:
                    idx = []
                    for k in range(best):
                        if abs(top + k * pitch - r["y"]) < 1.6:
                            idx.append(i)
                        else:
                            idx.append(find(top + k * pitch)[0])
                elif not inline:
                    # 单行名称落在号码行上/下 6.8pt 处
                    near = find(r["y"] - pitch / 2)
                    if not near:
                        near = find(r["y"] + pitch / 2)
                    if near:
                        idx = [i, near[0]]
                # 块内行与 pending 分离
                block = [rows[j] for j in sorted(set(idx))]
                pending = [p for p in pending
                           if not any(p is rows[j] for j in idx)]
                if pending and ("/" in r["code"] or len(idx) > 1):
                    flush_head()
                for j in idx:
                    used[j] = True

            note_rows = [p for p in pending
                         if is_note(p)
                         or p["name"].strip().startswith(("注释", "注意", "附注"))]
            if note_rows:
                txt = base.join_block([(p["name"], p["right"]) for p in note_rows], full_w)
                recs.append({"ipc": "", "point": "", "name": base.dedupe_lines(txt),
                             "page": pno})
                pending = [p for p in pending if p not in note_rows]

            pieces = [(p["name"], p["right"]) for p in pending]
            blk = sorted([rows[j] for j in idx], key=lambda z: z["y"])
            pieces += [(b["name"], b["right"]) for b in blk if b["name"]]
            # 点列：号码行自身没有点则从块内其他行取
            point = r["point"]
            if not point:
                for b in blk:
                    if b["point"]:
                        point = b["point"]
                        break
            if "/" not in r["code"]:
                point = ""
            name = base.join_block(pieces, full_w) if any(p[0] for p in pieces) else ""
            rec = {"ipc": r["code"], "point": point, "name": name, "page": pno}
            recs.append(rec)
            pending = []
            for j in idx:
                used[j] = True
            i += 1

            # 日期标签 / 底对齐续行
            j = i
            while j < len(rows) and not used[j] and not rows[j]["code"]:
                nm = rows[j]["name"]
                if DATE_ONLY.match(nm):
                    rec["name"] = base.join_block(
                        [(rec["name"], 0), (nm, rows[j]["right"])], full_w)
                    used[j] = True
                    j += 1
                    continue
                break
            i = j

    if pending:
        flush_head()
    for r in recs:
        r["name"] = base.dedupe_lines(r["name"])
    # 跨页续排：同一号码在下一页重复出现且上一条名称未闭合 → 合并
    merged = []
    for r in recs:
        if merged and r["ipc"] and r["ipc"] == merged[-1]["ipc"] \
                and not merged[-1]["name"].rstrip().endswith("]") \
                and r["page"] - merged[-1]["page"] <= 1:
            prev = merged[-1]
            prev["name"] = base.dedupe_lines(
                (prev["name"] + "\n" + r["name"]) if r["name"] else prev["name"])
            prev["page_end"] = r["page"]
        else:
            merged.append(r)
    # 部/大类/小类标题行（号码不含 /）清理：剔除误并进来的附注、小类索引正文
    for r in merged:
        if r["ipc"] and "/" not in r["ipc"] and r["name"]:
            nm = r["name"]
            for tok in ("附注", "小类索引"):
                nm = nm.split(tok)[0]
            nm = nm.strip()
            r["name"] = nm
    return merged


def run(part, patches_path=None, mode="auto"):
    pdf = rf"D:\工作\数据\IPC\202601版\IPC2026.01-{part}部.pdf"
    cols = base.detect_columns(pdf)
    patches = base.load_patches(patches_path) if patches_path else {}
    pages = page_rows(pdf, cols, patches)
    pitch = pitch_of(pages)
    recs = build(pages, cols["full_w"], mode, pitch, cols["name_x"])
    return cols, recs, pitch, len(patches)


if __name__ == "__main__":
    MODES = {"A": "bottom", "B": "bottom", "C": "center", "D": "center",
             "E": "auto", "F": "center", "G": "center", "H": "center"}
    for part in sys.argv[1:]:
        pp = f"patch_{part}.json"
        cols, recs, pitch, npatch = run(part, pp if os.path.exists(pp) else None,
                                        MODES.get(part, "auto"))
        d = base.diagnose(recs)
        print(part, MODES.get(part), "pitch", pitch, "patches", npatch)
        print(json.dumps(d, ensure_ascii=False))
        json.dump(recs, open(f"part_{part}_v5.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
