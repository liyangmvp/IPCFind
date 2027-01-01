# -*- coding: utf-8 -*-
"""修正 2008-2019 八个旧版 IPC 表里解析残留的“/0”尾错号。

口径依据：旧版 PDF 原文印刷的均为标准的“/00”主组号（部分行因排版/解析错位
被拆成“/0”并在名称里留下“／00 ……”残片）。逐类处理：
1) H01J7/0、H02P29/0、H02S99/0：同版没有 /00 条目，改为 /00 并清理名称前导残片；
2) G10L11/0：改 /00，名称为“（转入G10L25/00）”占位说明；
3) H01J37/0：/0 行名称才是 H01J37/00 的正确标题，用其覆盖已有 H01J37/00 的错误名称后删除 /0 行；
4) B24C7/0：删除，已有 B24C7/00 的名称按 PDF 原文补全；
5) H01H35/0、C07K2/0、A61K33/0、2018/2019 的 H01J7/0：已有正确 /00 条目，删除残渣行；
6) B08B2/0：原文不存在 B08B2 组，名称是 C12S 附注文字，删除。
"""
import csv, os, re, shutil, sys

ROOT = r"D:\工作\数据\IPC"
VERSIONS = ["2008.01", "2008.04", "2009.01", "2010.01", "2011.01", "2012.01", "2018.01", "2019.01"]
BACKUP = os.path.join(ROOT, "_backup_before_slash0")
B24C7_00_TITLE = "磨料的进料装置；磨料喷流的流动性，成分，或其他物理特性的控制"
DELETE_CODES = {"B08B2/0", "C07K2/0", "A61K33/0", "H01H35/0", "H01J37/0", "B24C7/0"}
RENAME_CODES = {"H01J7/0": "H01J7/00", "H02P29/0": "H02P29/00", "H02S99/0": "H02S99/00", "G10L11/0": "G10L11/00"}


def clean_name(s: str) -> str:
    s = s.replace("\ue010", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^[／/]\s*00\s*", "", s).strip()
    s = re.sub(r"^00\s+", "", s).strip()
    # 合并中文/中文之间因换行产生的空格
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)
    return s


def fix_version(v):
    csv_dir = os.path.join(ROOT, v, "csv")
    all_path = os.path.join(csv_dir, f"{v}-全部.csv")
    with open(all_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header, data = rows[0], rows[1:]

    bak_dir = os.path.join(BACKUP, v, "csv")
    os.makedirs(bak_dir, exist_ok=True)
    for fn in os.listdir(csv_dir):
        if fn.lower().endswith(".csv"):
            shutil.copy2(os.path.join(csv_dir, fn), os.path.join(bak_dir, fn))

    codes = {r[1] for r in data}
    out, log = [], []
    h01j37_row_name = next((clean_name(r[3]) for r in data if r[1] == "H01J37/0"), None)
    for r in data:
        part, ipc, point, name = r[0], r[1], r[2], r[3]
        if re.search(r"/0$", ipc):
            if ipc in DELETE_CODES:
                if ipc == "H01J37/0":
                    h01j37_row_name = clean_name(name)
                log.append(f"DEL {ipc}")
                continue
            if ipc == "H01J7/0" and "H01J7/00" in codes:
                log.append(f"DEL {ipc} (已有 H01J7/00)")
                continue
            if ipc in RENAME_CODES:
                new = RENAME_CODES[ipc]
                name = clean_name(name)
                log.append(f"REN {ipc} -> {new} | {name[:40]}")
                out.append([part, new, point, name])
                continue
            raise RuntimeError(f"{v}: 未覆盖的 /0 号码 {ipc}")
        if ipc == "H01J37/00" and h01j37_row_name:
            name = h01j37_row_name
            log.append("FIX H01J37/00 名称沿用 /0 行的正确标题")
        if ipc == "B24C7/00" and "B24C7/0" in codes:
            name = B24C7_00_TITLE
            log.append("FIX B24C7/00 名称按 PDF 原文补全")
        out.append([part, ipc, point, name])

    seen = set()
    for r in out:
        if r[1] in seen:
            raise RuntimeError(f"{v}: 处理后出现重复号码 {r[1]}")
        seen.add(r[1])

    with open(all_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(out)

    # 同步分部 CSV：按全表顺序重写
    for p in "ABCDEFGH":
        p_path = os.path.join(csv_dir, f"{v}-{p}.csv")
        if os.path.exists(p_path):
            with open(p_path, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows([r for r in out if r[0] == p])
    print(f"== {v}: {len(data)} -> {len(out)}")
    for l in log:
        print("   ", l)


if __name__ == "__main__":
    for v in (sys.argv[1:] or VERSIONS):
        fix_version(v)
