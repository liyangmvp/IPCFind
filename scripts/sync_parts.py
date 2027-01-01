# -*- coding: utf-8 -*-
"""修复并整合:
A. 2022/2023: 用UTF-8分部csv重建全部.csv(修复GBK+?损坏), 并把用户删除的多余重复行同步到分部。
B. A类8版: 分部csv以清洗后的全部.csv为准重建(去掉分部里的跨页重复/碎片)。"""
import csv, os, re, shutil, collections

ROOT = r"D:\工作\数据\IPC"
BK = os.path.join(ROOT, "_backup_before_sync")
HDR = ["part", "ipc", "point", "ipc_name"]

# 用户在全部.csv里保留的那一行(号码 -> 保留名称归一化后的前缀判断)
KEEP = {
    "2022.01": {"B62J25/00": "脚踏板", "G01K13/00": "特殊用途温度计"},
    "2023.01": {"A24F47/00": "在其他类未列入的吸烟者用品", "B07B11/00": "使用气流将固体从固体中分离",
                "B63B59/00": "专门适用于船只的船体防护装置", "F23J15/00": "处理烟或废气装置",
                "G01K13/00": "特殊用途温度计"},
}

def norm(s): return re.sub(r"\s+", "", s)

def backup(v, names):
    dst = os.path.join(BK, v)
    os.makedirs(dst, exist_ok=True)
    for n in names:
        p = os.path.join(ROOT, v, "csv", n)
        if os.path.exists(p) and not os.path.exists(os.path.join(dst, n)):
            shutil.copy2(p, os.path.join(dst, n))

def write_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(HDR); w.writerows(rows)

# ---------- A: 2022/2023 ----------
for v, keep in KEEP.items():
    d = os.path.join(ROOT, v, "csv")
    backup(v, [f"{v}-{p}.csv" for p in "ABCDEFGH"] + [f"{v}-全部.csv"])
    allrows = []
    for p in "ABCDEFGH":
        fp = os.path.join(d, f"{v}-{p}.csv")
        if not os.path.exists(fp): continue
        rows = list(csv.reader(open(fp, encoding="utf-8-sig")))[1:]
        rows = [r for r in rows if len(r) >= 4]
        out = []
        removed = 0
        for r in rows:
            k = norm(r[1])
            if k in keep:
                key = keep[k]
                if key in norm(r[3]) and "?" not in r[3]:
                    out.append(r); continue
                # 若保留行不匹配则保留所有(避免误删)
                out.append(r); continue
            out.append(r)
        # 对目标号做显式判定: 每组只留含保留关键字的行
        for k, kw in keep.items():
            grp = [r for r in out if norm(r[1]) == k]
            if len(grp) > 1:
                good = [r for r in grp if kw in norm(r[3])]
                if len(good) == 1:
                    out = [r for r in out if norm(r[1]) != k or r is good[0]]
                    removed += len(grp) - 1
                else:
                    print(f"  !! {v} {k} 保留行定位失败, 跳过")
        print(f"{v} {p}: 删{removed}行 -> {len(out)}")
        write_csv(fp, out)
        allrows += out
    write_csv(os.path.join(d, f"{v}-全部.csv"), allrows)
    print(f"{v} 全部.csv 重建: {len(allrows)} 行 (utf-8-sig)")

# ---------- B: A类8版 分部按全部重建 ----------
for v in ["2008.01","2008.04","2009.01","2010.01","2011.01","2012.01","2018.01","2019.01"]:
    d = os.path.join(ROOT, v, "csv")
    backup(v, [f"{v}-{p}.csv" for p in "ABCDEFGH"])
    rows = [r for r in list(csv.reader(open(os.path.join(d, f"{v}-全部.csv"), encoding="utf-8-sig")))[1:] if len(r) >= 4]
    byp = collections.defaultdict(list)
    for r in rows: byp[r[0]].append(r)
    before = 0
    for p in "ABCDEFGH":
        fp = os.path.join(d, f"{v}-{p}.csv")
        if os.path.exists(fp):
            before += len([r for r in list(csv.reader(open(fp, encoding="utf-8-sig")))[1:] if len(r) >= 4])
    for p in "ABCDEFGH":
        if byp.get(p): write_csv(os.path.join(d, f"{v}-{p}.csv"), byp[p])
    print(f"{v} 分部重建: {before} -> {len(rows)} (去重 {before-len(rows)} 行)")
print("DONE")
