# -*- coding: utf-8 -*-
"""2020.01 版 PDF 解析 v2（坐标/换行修复版）。

2020 的 PDF 是 Word 转出的「号码列 + 名称列」排版，号码过长时会折行：
    行A: 号码前半截（行尾无空格）        例 'A61B17/320'
    行B: 折出的尾数（可能带本行名称）    例 '1 ' 或 '2 苯磺唑酮[2006.01]'
    或：行A 已带名称，尾数折到后续行（甚至翻页后）
原 parse_c.py 的状态机把折出的尾数当成了名称文字，导致 1 级/2 级号码被截短、
同号重复、名称里混入数字与后续条目。本脚本按「行尾是否带空白」区分完整号码行
与折行号码块，把尾数拼回号码，并支持同行「号码+名称」、名称跨行续接。

输出列: part, ipc, point(0~7 数字字符串), ipc_name
用法: python parse_2020.py [--out 目录]
"""
import csv, os, re, sys
import pymupdf

ROOT = r"D:\工作\数据\IPC"
VER = "2020.01"
PARTS = "ABCDEFGH"

RE_CODE = re.compile(r"^([A-H]\d{2}[A-Z]?(?:\d+/\d*|\d+)?)(?:[ \u3000]+(.*))?$")
RE_DOTS = re.compile(r"^([·•．\.](?:[ \u3000]*[·•．\.])*)[ \u3000]*(.*)$")
RE_YEAR = re.compile(r"\[(\d{4}\.\d{2})\]")
RE_BRACKET = re.compile(r"〔[^〕]*〕")
RE_PAGE_TAIL = re.compile(r"\s+\d{1,3}$")
RE_YEAR_ONLY = re.compile(r"^(?:\[(\d{4}\.\d{2})\][ \u3000]*)+$")


def page_lines(pg):
    """按 PyMuPDF 阅读顺序返回 (x0, 文本行)，与 get_text() 行序一致且带横坐标。"""
    out = []
    for b in pg.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b["lines"]:
            t = "".join(s["text"] for s in l["spans"])
            if t.strip():
                out.append((l["bbox"][0], t))
    return out


def clean_piece(s):
    s = RE_BRACKET.sub("", s)
    s = RE_YEAR.sub("", s)
    return s.replace("\r", " ").replace("\n", " ").strip()


def parse_pdf(path, part, log):
    doc = pymupdf.open(path)
    rows = []
    cur = None                 # [part, code, point, [name pieces]]
    await_suffix = False
    in_index = False

    def flush():
        nonlocal cur
        if cur is not None:
            name = " ".join(p for p in cur[3] if p)
            name = re.sub(r"\s+", " ", name).strip()
            name = RE_PAGE_TAIL.sub("", name).strip()
            rows.append([part, cur[1], cur[2], name])
            cur = None

    def new_entry(code):
        nonlocal cur
        flush()
        cur = [part, code, "0", []]

    for pno in range(len(doc)):
        for x0, raw in page_lines(doc[pno]):
            s = raw.strip()
            if not s:
                continue
            left_col = x0 < 130          # 号码栏 x≈90/95，名称栏 x≈156/160
            # 小类索引块：整段丢弃，直到出现号码行
            if s == "小类索引":
                in_index = True
                continue
            m = RE_CODE.match(s)
            is_code = bool(m) and left_col and (m.group(1)[:1] in PARTS)
            if in_index:
                if is_code and ("/" in m.group(1) or len(m.group(1)) <= 4):
                    in_index = False
                else:
                    continue
            if RE_YEAR_ONLY.match(s):
                continue
            if s in ("A", "B", "C", "D", "E", "F", "G", "H"):
                continue
            if re.match(r"^[A-H] ?部——", s) or s.startswith("分部："):
                continue

            # 折行尾数行（只对刚由折行号码块开启、尚未拼上尾数的条目生效）
            if cur is not None and await_suffix and re.fullmatch(r"\d{1,3}", s):
                cur[1] += s
                await_suffix = False
                continue

            if is_code:
                code = m.group(1)
                rest = (m.group(2) or "").strip()
                # 折行号码块：整行只有号码、且行尾没有空白（名称同行且长到折行的行也会无行尾空格，
                # 但那种行带 rest，不能算折行块）
                chunk = ("/" in code) and not rest and not raw[-1].isspace()
                new_entry(code)
                await_suffix = chunk
                if rest:
                    dm = RE_DOTS.match(rest)
                    if dm and cur[2] == "0" and not cur[3]:
                        cur[2] = str(len(re.findall(r"[·•．\.]", dm.group(1))))
                        rest = dm.group(2)
                    if rest:
                        cur[3].append(clean_piece(rest))
                continue

            # 普通文本行：名称/续行/附注
            if cur is None:
                continue
            dm = RE_DOTS.match(s)
            if dm and not cur[3] and cur[2] == "0":
                cur[2] = str(len(re.findall(r"[·•．\.]", dm.group(1))))
                s2 = dm.group(2)
            else:
                s2 = s
            s2 = clean_piece(s2)
            if s2:
                cur[3].append(s2)
    flush()
    log.append((part, len(rows), len(doc)))
    return rows


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    all_rows, log = [], []
    for part in PARTS:
        pdf = os.path.join(ROOT, VER, "pdf", f"{VER}-{part}.pdf")
        rows = parse_pdf(pdf, part, log)
        all_rows.extend(rows)
        with open(os.path.join(outdir, f"{VER}-{part}.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f); w.writerow(["part", "ipc", "point", "ipc_name"]); w.writerows(rows)
        print(f"  {VER} {part}: {len(rows)} 行")
    with open(os.path.join(outdir, f"{VER}-全部.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["part", "ipc", "point", "ipc_name"]); w.writerows(all_rows)
    print(f"  {VER} 合计 {len(all_rows)} 行 -> {outdir}")


if __name__ == "__main__":
    out = os.path.join(ROOT, VER, "csv_new")
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    main(out)
