# -*- coding: utf-8 -*-
"""2022.01 H 部 PDF 解析 v2（换行号码修复版）。

2022 H 部 PDF 是「号码列(x≈95) + 层级点列(x≈163) + 名称列(x≈226)」三栏排版，
8 位小组号末位折行时：行A = 号码前截（行尾无空白，如 'H01L27/115'），
行B = 折出的尾数（'02 '），随后是纯点层级行（'.......'）与名称行
（名称行还带一层"· · ·"装饰点）。原 parse_c.py 把 '02' 当成名称文字，
导致 145 组同号重复。本脚本按坐标与行尾空白把尾数拼回号码，点列长度作层级。
输出列: part, ipc, point(0~7 数字字符串), ipc_name
用法: python parse_2022H.py [--out 目录]
"""
import collections, csv, os, re, sys
import pymupdf

ROOT = r"D:\工作\数据\IPC"
VER = "2022.01"
PART = "H"

RE_CODE = re.compile(r"^([A-H]\d{2}[A-Z]?(?:\d+/\d*|\d+)?)(?:[ \u3000]+(.*))?$")
RE_DOTS_ONLY = re.compile(r"^[.·•．]+$")
RE_LEAD_DECO = re.compile(r"^[ \u3000]*([.·•．](?:[ \u3000]*[.·•．])*)[ \u3000]*(.*)$")
RE_YEAR = re.compile(r"\[(\d{4}\.\d{2})\]")
RE_BRACKET = re.compile(r"〔[^〕]*〕")
RE_PAGE_TAIL = re.compile(r"\s+\d{1,3}$")
RE_YEAR_ONLY = re.compile(r"^(?:\[(\d{4}\.\d{2})\][ \u3000]*)+$")


def page_lines(pg):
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


def parse(path):
    doc = pymupdf.open(path)
    rows = []
    cur = None                 # [part, code, point, [name pieces]]
    await_suffix = False
    pending_point = None
    in_index = False

    def flush():
        nonlocal cur
        if cur is not None:
            name = " ".join(p for p in cur[3] if p)
            name = re.sub(r"\s+", " ", name).strip()
            name = RE_PAGE_TAIL.sub("", name).strip()
            rows.append([PART, cur[1], cur[2], name])
            cur = None

    for pno in range(len(doc)):
        for x0, raw in page_lines(doc[pno]):
            s = raw.strip()
            if not s:
                continue
            left_col = x0 < 130
            if s == "小类索引":
                in_index = True
                continue
            m = RE_CODE.match(s)
            is_code = bool(m) and left_col
            if in_index:
                if is_code:
                    in_index = False
                else:
                    continue
            if RE_YEAR_ONLY.match(s):
                continue
            if s in ("A", "B", "C", "D", "E", "F", "G", "H"):
                continue
            if re.match(r"^[A-H] ?部——", s) or s.startswith("分部："):
                continue

            if cur is not None and await_suffix and left_col and re.fullmatch(r"\d{1,3}", s):
                cur[1] += s
                await_suffix = False
                continue

            if is_code:
                code = m.group(1)
                rest = (m.group(2) or "").strip()
                chunk = ("/" in code) and not raw[-1].isspace()
                flush()
                cur = [PART, code, "0", []]
                await_suffix = chunk
                pending_point = None
                if rest:
                    dm = RE_LEAD_DECO.match(rest)
                    if dm:
                        pending_point = len(re.findall(r"[.·•．]", dm.group(1)))
                        rest = dm.group(2)
                    if rest:
                        cur[3].append(clean_piece(rest))
                continue

            # 纯点层级行
            if RE_DOTS_ONLY.match(s) and pending_point is None:
                pending_point = len(s)
                continue

            if cur is None:
                continue
            if RE_DOTS_ONLY.match(s):
                continue
            dm = RE_LEAD_DECO.match(s)
            s2 = dm.group(2) if dm else s
            if dm and pending_point is None and not cur[3]:
                pending_point = len(re.findall(r"[.·•．]", dm.group(1)))
            if pending_point is not None and not cur[3]:
                cur[2] = str(pending_point)
            s2 = clean_piece(s2)
            if s2:
                cur[3].append(s2)
    flush()
    return rows


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    pdf = os.path.join(ROOT, VER, "pdf", f"{VER}-{PART}.pdf")
    rows = parse(pdf)
    with open(os.path.join(outdir, f"{VER}-{PART}.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["part", "ipc", "point", "ipc_name"]); w.writerows(rows)
    print(f"  {VER} {PART}: {len(rows)} 行 -> {outdir}")


if __name__ == "__main__":
    out = os.path.join(ROOT, VER, "csv_new")
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    main(out)
