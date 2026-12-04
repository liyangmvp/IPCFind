# -*- coding: utf-8 -*-
"""从解析产物导出最终数据：去空号碎片、同号去重、数据集 json(.gz)、CSV、审核 Excel"""
import csv
import gzip
import json
import os
import re
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

SRC = os.path.dirname(os.path.abspath(__file__))
PROJ_DATA = r"D:\工作\开发\IPC\ipc-lookup\data"
RES_DATA = r"D:\工作\开发\IPC\ipc-lookup\src\IpcLookup\Resources\data"
CSV_DIR = r"D:\工作\数据\IPC"
PARTS = "ABCDEFGH"
VERSIONS = {"2026": "2026.01", "2025": "2025.01"}


def is_group_title(s):
    """无号码的导引标题，如「犁」「耙」「手动工具」"""
    t = (s or "").strip()
    if not t or len(t) > 12:
        return False
    for bad in ("附注", "[", "（", "(", "。", "；", "："):
        if bad in t:
            return False
    return True


DROP_HEADS = ("附注", "注释", "小类索引")


def norm(s):
    return re.sub(r"\s+", "", s or "")


def dedup_prefix(name):
    """名称被拼成 "X…X…" 时截掉重复的第二段（跨页/附注块重复拼接的产物）"""
    n = norm(name)
    if len(n) < 40:
        return name
    key = n[:24]
    p = n.find(key, 1)
    if p <= 0:
        return name
    cnt = 0
    for i, ch in enumerate(name):
        if not ch.isspace():
            cnt += 1
        if cnt == p:
            return name[:i].strip()
    return name


def clean_rows(recs):
    """等价于 load_all.py 的 rows_of + attach_headers：
    多行名称合并（重叠处去重）、导引标题单列、附注块挂到后继号码"""
    out = []
    for r in recs:
        ipc = (r["ipc"] or "").strip()
        point = (r["point"] or "").strip()
        name = (r["name"] or "").strip().replace("\r", "")
        name = re.split(r"\n?小类索引", name)[0].strip()     # 小类索引不是名称
        if "\n" in name:
            lines = [x.strip() for x in name.split("\n") if x.strip()]
            while len(lines) > 1 and is_group_title(lines[0]):
                out.append(("", "", lines[0]))
                lines = lines[1:]
            buf = lines[0]
            for ln in lines[1:]:
                for k in range(min(6, len(buf), len(ln)), 0, -1):
                    if buf.endswith(ln[:k]):
                        buf += ln[k:]
                        break
                else:
                    buf += ln
            name = buf
        out.append((ipc, point, name))

    # 附注块（无号码）挂到其后紧邻的号码行
    rows, head = [], []
    for ipc, point, name in out:
        if not ipc and name:
            head.append(name)
            continue
        if ipc:
            if head:
                joined = "".join(head).strip()
                if joined in DROP_HEADS:
                    pass                                  # 纯标签，丢掉
                elif len(head) == 1 and is_group_title(head[0]):
                    rows.append(("", "", head[0].strip()))
                elif norm(joined)[:24] and norm(joined)[:24] in norm(name):
                    pass                                  # 名称里已有同样内容，别重复拼
                else:
                    name = joined + name
                head = []
            rows.append((ipc, point, name))
    for h in head:
        rows.append(("", "", h))
    return [(ipc, point, dedup_prefix(name)) for ipc, point, name in rows]


def tidy(rows):
    """同一号码出现多条时保留名称最长的那条（通常是正文条目）；空号导引标题去重"""
    best, order = {}, []
    for ipc, point, name in rows:
        key = ipc if ipc else "~" + name
        if key not in best:
            best[key] = (ipc, point, name)
            order.append(key)
        elif ipc and len(name) > len(best[key][2]):
            best[key] = (ipc, point, name)
    return [best[k] for k in order]


def load(tag, part):
    f = os.path.join(SRC, f"part_{part}_v5.json" if tag == "2026" else f"p2025_{part}.json")
    return json.load(open(f, encoding="utf-8"))


def build(tag):
    ver = VERSIONS[tag]
    records, per_part = [], {}
    for part in PARTS:
        rows = tidy(clean_rows(load(tag, part)))
        per_part[part] = [{"ipc": i, "point": p, "name": n} for i, p, n in rows]
        for i, p, n in rows:
            records.append({"part": part, "ipc": i, "point": p, "name": n})
        print(f"  {tag} {part}: {len(rows)} ({sum(1 for r in rows if r[0])} 有号)")

    ds = {
        "schema": 1,
        "version": ver,
        "source": f"IPC {ver} (WIPO)",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "count": len(records),
        "parts": list(PARTS),
        "records": records,
    }
    payload = json.dumps(ds, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    for d in (PROJ_DATA, RES_DATA):
        os.makedirs(d, exist_ok=True)
        base = os.path.join(d, f"ipc_{ver}")
        open(base + ".json", "wb").write(payload)
        with gzip.open(base + ".json.gz", "wb", compresslevel=9) as f:
            f.write(payload)
    gz = gzip.compress(payload, 9)
    print(f"  dataset {ver}: {len(records)} records, json {len(payload)/1048576:.2f} MiB, gz {len(gz)/1048576:.2f} MiB")
    return ds, per_part


def write_csv(ver, per_part):
    """分部 CSV + 合并 CSV（UTF-8-BOM，Excel 直接打开不乱码）"""
    n = 0
    for part in PARTS:
        path = os.path.join(CSV_DIR, f"{ver.replace('.', '')}版{part}部_IPC分类表.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["part", "ipc", "point", "ipc_name"])
            for r in per_part[part]:
                w.writerow([part, r["ipc"], r["point"] or "", r["name"] or ""])
                n += 1
    path = os.path.join(CSV_DIR, f"{ver.replace('.', '')}版IPC分类表_全部.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["part", "ipc", "point", "ipc_name"])
        for part in PARTS:
            for r in per_part[part]:
                w.writerow([part, r["ipc"], r["point"] or "", r["name"] or ""])
    print(f"  csv {ver}: {n} rows")


def write_xlsx(ver, per_part, count):
    wb = Workbook()
    ws0 = wb.active
    ws0.title = "说明"
    ws0["A1"] = f"IPC {ver} 分类表解析结果（审核用）"
    ws0["A1"].font = Font(bold=True, size=14)
    rows = [
        ("版本", f"IPC {ver}"),
        ("来源", "WIPO《国际专利分类表》PDF，共 8 部（A–H）"),
        ("记录总数", f"{count:,}"),
        ("列含义", "ipc=分类号（A/A01/A01B 这类标题也在本列）；point=纸面层级点；ipc_name=名称"),
        ("处理", "页码/目录页/目录点线已剔除；空名称、只剩 [2006.01] 标签的坏记录已按另一版本或原 PDF 补齐；同一号码重复的保留正文条目"),
        ("生成时间", datetime.now().strftime("%Y-%m-%d %H:%M")),
    ]
    for i, (k, v) in enumerate(rows, start=3):
        ws0[f"A{i}"] = k
        ws0[f"A{i}"].font = Font(bold=True)
        ws0[f"B{i}"] = v
    ws0.column_dimensions["A"].width = 12
    ws0.column_dimensions["B"].width = 100

    head = PatternFill("solid", fgColor="EEF3FF")
    for part in PARTS:
        ws = wb.create_sheet(f"{part}部")
        ws.append(["ipc", "point", "ipc_name"])
        for c in range(1, 4):
            cell = ws.cell(row=1, column=c)
            cell.font = Font(bold=True)
            cell.fill = head
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for r in per_part[part]:
            ws.append([r["ipc"], r["point"] or "", r["name"] or ""])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:C{ws.max_row}"
        ws.column_dimensions["A"].width = 18
        ws.column_dimensions["B"].width = 10
        ws.column_dimensions["C"].width = 86
    path = os.path.join(CSV_DIR, f"{ver.replace('.', '')}版IPC分类表_审核.xlsx")
    wb.save(path)
    print(f"  xlsx {ver}: {path} {os.path.getsize(path) / 1048576:.2f} MiB")


if __name__ == "__main__":
    for tag in ("2026", "2025"):
        print("====", VERSIONS[tag])
        ds, per_part = build(tag)
        write_csv(VERSIONS[tag], per_part)
        write_xlsx(VERSIONS[tag], per_part, ds["count"])
